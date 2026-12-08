import copy
import hashlib
import json
from pathlib import Path
import re
import shlex
import os
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from _project_settings import parse_project
from .catalog import artifact_slices, find_artifact, symbols
from .common import no_symlinks

WRAPPERS = {'funtee': 'WangMaiFunteeIntegration', 'qm': 'WangMaiQMIntegration', 'sigmob': 'WangMaiSigmobIntegration'}
SYSTEM_FRAMEWORKS = set('UIKit Foundation CoreGraphics CoreMedia CoreVideo AVFoundation AudioToolbox WebKit StoreKit Security SystemConfiguration AdSupport AppTrackingTransparency CoreTelephony CoreLocation ImageIO MobileCoreServices UniformTypeIdentifiers CFNetwork QuartzCore Accelerate JavaScriptCore SafariServices MediaPlayer Photos CoreMotion Metal MetalKit Network UserNotifications MapKit'.split())


def object_id(label):
    return hashlib.sha256(('WangMaiConfiguration:' + label).encode()).hexdigest()[:24].upper()


def render(value):
    if isinstance(value, dict):
        return '{\n' + ''.join(json.dumps(str(k), ensure_ascii=False) + ' = ' + render(v) + ';\n' for k, v in value.items()) + '}'
    if isinstance(value, list):
        return '(' + ''.join(render(v) + ',' for v in value) + ')'
    return json.dumps(str(value), ensure_ascii=False)


def canonical_url(url):
    return url.replace('git@github.com:', 'https://github.com/').removesuffix('.git').rstrip('/').lower()



class Project:
    def __init__(self, path, workspace=None):
        self.path = no_symlinks(path)
        if self.path.suffix != '.xcodeproj':
            raise ValueError('请指定 .xcodeproj')
        self.file = no_symlinks(self.path / 'project.pbxproj')
        self.text = self.file.read_text()
        self.node = parse_project(self.text)
        self.data = self.node.value
        self.objects = self.data['objects']
        self.project_id = self.data['rootObject']
        if self.objects[self.project_id].get('isa') != 'PBXProject':
            raise ValueError('工程根对象不合法')
        self.targets = {key: value for key, value in self.objects.items() if value.get('isa') == 'PBXNativeTarget' and value.get('productType') == 'com.apple.product-type.application'}
        if not self.targets:
            raise ValueError('工程没有 App Target')
        self.workspace = self._workspace(workspace)
        self.checkouts = None
        self._package_cache = {}
        self._binary_cache = {}

    def _workspace(self, workspace):
        candidate = Path(workspace) if workspace else self.path.with_suffix('.xcworkspace')
        if not candidate.exists():
            if workspace:
                raise ValueError('workspace 不存在')
            return None
        candidate = no_symlinks(candidate)
        source = candidate / 'contents.xcworkspacedata'
        if not source.is_file():
            raise ValueError('workspace 内容缺失')
        contains_project = False
        for ref in ET.parse(source).iter('FileRef'):
            location = ref.attrib.get('location', '')
            if not location.startswith(('group:', 'container:')):
                raise ValueError('不支持此 workspace 工程定位方式')
            path = (candidate.parent / location.split(':', 1)[1]).resolve()
            contains_project |= path == self.path.resolve()
            if path.suffix == '.xcodeproj' and path != self.path.resolve():
                data = parse_project((path / 'project.pbxproj').read_text()).value
                if any(o.get('productType') == 'com.apple.product-type.application' for o in data['objects'].values()):
                    raise ValueError('暂不支持同 workspace 中多个独立 App 工程')
        if not contains_project:
            raise ValueError('workspace 未包含指定工程')
        return candidate

    def target_id(self, value):
        if value in self.targets:
            return value
        matches = [key for key, item in self.targets.items() if item['name'] == value]
        if len(matches) != 1:
            raise ValueError('不能唯一定位 App Target：' + str(value))
        return matches[0]

    def file_reference(self, key):
        item = self.objects.get(key, {})
        path = item.get('path', item.get('name', ''))
        if not path:
            return None
        path = path.replace('$(SRCROOT)', str(self.path.parent)).replace('${SRCROOT}', str(self.path.parent))
        if '$' in path:
            return None
        if Path(path).is_absolute():
            return Path(path).resolve()
        tree = item.get('sourceTree', '<group>')
        parent = self.path.parent
        if tree == '<group>':
            seen = {key}
            current = key
            while True:
                groups = [(k, g) for k, g in self.objects.items() if g.get('isa') == 'PBXGroup' and current in g.get('children', [])]
                if not groups:
                    break
                if len(groups) != 1 or groups[0][0] in seen:
                    raise ValueError('文件组引用存在歧义或循环')
                current, group = groups[0]
                seen.add(current)
                if group.get('sourceTree') == 'SOURCE_ROOT':
                    parent = self.path.parent / group.get('path', '')
                    break
                if group.get('path'):
                    path = str(Path(group['path']) / path)
        elif tree not in ['SOURCE_ROOT', '<absolute>']:
            return None
        return (parent / path).resolve()

    def linked_inputs(self, target):
        paths, products, resources = [], [], []
        app = self.targets[target]
        for phase_id in app.get('buildPhases', []):
            phase = self.objects.get(phase_id, {})
            if phase.get('isa') not in ['PBXFrameworksBuildPhase', 'PBXResourcesBuildPhase']:
                continue
            for key in phase.get('files', []):
                entry = self.objects.get(key, {})
                if entry.get('productRef'):
                    products.append(self.objects.get(entry['productRef'], {}).get('productName', ''))
                if entry.get('fileRef'):
                    path = self.file_reference(entry['fileRef'])
                    if path:
                        (paths if phase['isa'] == 'PBXFrameworksBuildPhase' else resources).append(path)
        return paths, products, resources

    def linked_products(self, target):
        app = self.targets[target]
        return [self.objects[self.objects[key]['productRef']]
                for phase in app.get('buildPhases', []) if self.objects[phase].get('isa') == 'PBXFrameworksBuildPhase'
                for key in self.objects[phase].get('files', []) if self.objects.get(key, {}).get('productRef') in self.objects]

    def _product_binary(self, product, provider_root):
        """只证明显式产品直连本地二进制；包装/传递依赖暂不推断。"""
        reference = self.objects.get(product.get('package'), {})
        if reference.get('isa') == 'XCLocalSwiftPackageReference':
            folder = (self.path.parent / reference.get('relativePath', '')).resolve()
        elif reference.get('isa') == 'XCRemoteSwiftPackageReference':
            identity = reference.get('repositoryURL', '').rsplit('/', 1)[-1].removesuffix('.git').lower()
            folder = next((p for p in Path(self.checkouts).iterdir() if p.name.lower() == identity and p.is_dir()), None) if self.checkouts else None
            if folder is None:
                return None
            remote = subprocess.run(['git', 'remote', 'get-url', 'origin'], cwd=folder, text=True, capture_output=True, timeout=15)
            if remote.returncode or canonical_url(remote.stdout.strip()) != canonical_url(reference['repositoryURL']):
                return None
            lock = self.workspace / 'xcshareddata/swiftpm/Package.resolved' if self.workspace else self.path / 'project.xcworkspace/xcshareddata/swiftpm/Package.resolved'
            if not lock.is_file():
                return None
            resolved = json.loads(lock.read_text())
            pins = resolved.get('pins', resolved.get('object', {}).get('pins', []))
            matches = [p for p in pins if canonical_url(p.get('location', p.get('repositoryURL', ''))) == canonical_url(reference['repositoryURL'])]
            head = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=folder, text=True, capture_output=True, timeout=15)
            if len(matches) != 1 or head.returncode or head.stdout.strip() != matches[0].get('state', {}).get('revision'):
                return None
        else:
            return None
        folder = no_symlinks(folder)
        if folder not in self._package_cache:
            with tempfile.TemporaryDirectory(prefix='wm-manifest-') as cache:
                env = dict(os.environ, CLANG_MODULE_CACHE_PATH=cache, SWIFTPM_MODULECACHE_OVERRIDE=cache)
                result = subprocess.run(['/usr/bin/swift', 'package', '--package-path', str(folder), 'dump-package'],
                                        text=True, capture_output=True, env=env, timeout=45)
            if result.returncode:
                raise ValueError('不能验证宿主 SPM 实际清单：' + result.stderr[-1000:])
            self._package_cache[folder] = json.loads(result.stdout)
        manifest = self._package_cache[folder]
        products = [p for p in manifest['products'] if p['name'] == product.get('productName')]
        if len(products) != 1 or len(products[0]['targets']) != 1:
            return None
        targets = [t for t in manifest['targets'] if t['name'] == products[0]['targets'][0] and t.get('type') == 'binary']
        if len(targets) != 1 or not targets[0].get('path'):
            return None
        path = no_symlinks(folder / targets[0]['path'])
        return path if path.is_relative_to(folder) else None

    def provider_evidence(self, channel, provider_root, target):
        paths, products, resources = self.linked_inputs(target)
        root = Path(provider_root).resolve()
        app = self.targets[target]
        components = {name: find_artifact(root, name).resolve() for name in channel['vendorContracts']}
        resource_names = [p.name for p in resources if p == root or p.is_relative_to(root)]
        # 同名组件来自多个显式链接入口时，不能把找到的一套当作唯一供应。
        for name in components:
            count = sum(p.name in [name + '.xcframework', name + '.framework', 'lib' + name + '.a'] for p in paths)
            count += sum(p.get('productName') == name for p in self.linked_products(target))
            if count > 1:
                return {'linked': False}
            configs = self.objects[app['buildConfigurationList']]['buildConfigurations']
            for key in configs:
                config = self.objects[key]
                raw = config.get('buildSettings', {}).get('OTHER_LDFLAGS')
                if raw and (name in str(raw) or ('$(inherited)' not in str(raw) and '${inherited}' not in str(raw))):
                    return {'linked': False}
                ref = config.get('baseConfigurationReference')
                base = self.file_reference(ref) if ref else None
                if count and base and base.is_file() and name in base.read_text():
                    return {'linked': False}
        if all(path in paths for path in components.values()):
            return {'linked': True, 'kind': 'manual', 'target': target, 'resources': resource_names}
        linked = {p.get('productName'): p for p in self.linked_products(target)}
        if all(name in linked and self._product_binary(linked[name], root) == path for name, path in components.items()):
            return {'linked': True, 'kind': 'spm', 'target': target, 'resources': resource_names}
        # Pods 的加工切片和条件化链接尚未取得每平台的实际解析证据。
        # 不按名字/目录存在推断已供应，首版拒绝此自动复用方式。
        return {'linked': False, 'target': target, 'resources': []}

    def existing_vendors(self, channel, provider_root=None):
        names = set(channel['vendorContracts'])
        result = []
        for target in self.targets:
            for phase_id in self.targets[target].get('buildPhases', []):
                phase = self.objects[phase_id]
                if phase.get('isa') != 'PBXFrameworksBuildPhase':
                    continue
                for entry in phase.get('files', []):
                    reference = self.objects.get(self.objects.get(entry, {}).get('fileRef'), {})
                    if reference.get('sourceTree') == 'BUILT_PRODUCTS_DIR':
                        raise ValueError('不能证明 BUILT_PRODUCTS_DIR 二进制的供应闭包，请先审计或统一供应')
            paths, products, resources = self.linked_inputs(target)
            for name in names:
                if name in products or any(p.name in [name + '.xcframework', name + '.framework', 'lib' + name + '.a'] for p in paths):
                    result.append({'target': target, 'name': name})
            for path in resources:
                if path.name in channel.get('vendorResources', []):
                    result.append({'target': target, 'name': path.name})
            owned = set(WRAPPERS.values()) | {'AdWangMaiSDK'}
            known = {'OneAdSDK', 'QuMengAdSDK', 'WindSDK', 'WindFoundation'}
            unknown = set(products) - owned - known
            if unknown:
                raise ValueError('不能证明非受管 SPM 产品的供应闭包，请先审计或统一供应：' + ', '.join(sorted(unknown)))
            allowed_packages = {p.get('package') for t in self.targets for p in self.linked_products(t) if p.get('productName') in known | owned}
            for key in self.objects[self.project_id].get('packageReferences', []):
                if key not in allowed_packages and key != object_id('package'):
                    raise ValueError('不能证明未受管仓库的供应闭包，请先审计或统一供应')
            for product in self.linked_products(target):
                name = product.get('productName')
                if name not in known:
                    continue
                binary = self._product_binary(product, provider_root or self.path.parent)
                if binary is None or binary.stem != name:
                    raise ValueError('不能证明厂商 SPM 产品的实际二进制供应：' + name)
                if binary not in self._binary_cache:
                    self._binary_cache[binary] = set().union(*(symbols(s['binary']) for s in artifact_slices(binary, name)))
                for contract in channel['vendorContracts'].values():
                    expected = set(contract.get('definedClasses', [])) | set().union(*(set(s['requiredSymbols']) for s in contract['slices']))
                    if expected & self._binary_cache[binary]:
                        if name not in names:
                            raise ValueError('另外的 SPM 厂商二进制夹带所选 SDK，存在重复供应')
                        result.append({'target': target, 'name': name + ' 二进制厂商供应'})
            for path in paths:
                if path.suffix in ['.a', '.framework', '.xcframework'] and path.stem.removeprefix('lib') not in known | {'AdWangMaiSDK'}:
                    raise ValueError('不能证明非受管二进制的供应闭包，请先审计或统一供应：' + path.name)
                name = path.stem.removeprefix('lib')
                if name in known and name not in names:
                    defined = set().union(*(symbols(s['binary']) for s in artifact_slices(path, name)))
                    if any((set(contract.get('definedClasses', [])) | set().union(*(set(s['requiredSymbols']) for s in contract['slices']))) & defined for contract in channel['vendorContracts'].values()):
                        raise ValueError('另外的手工厂商二进制夹带所选 SDK，存在重复供应')
            # Pods 即使没有手动 Framework 引用，也由当前 Target 的 xcconfig 供应。
            config_ids = self.objects.get(self.targets[target].get('buildConfigurationList'), {}).get('buildConfigurations', []) + self.objects.get(self.objects[self.project_id].get('buildConfigurationList'), {}).get('buildConfigurations', [])
            for config_id in config_ids:
                settings = self.objects[config_id].get('buildSettings', {})
                for key, value in settings.items():
                    if key.startswith('OTHER_LDFLAGS'):
                        text = ' '.join(value) if isinstance(value, list) else str(value)
                        if any(re.search(r'(?<![A-Za-z0-9_])(?:-l)?' + re.escape(name) + r'(?![A-Za-z0-9_])', text) for name in names):
                            result.append({'target': target, 'name': 'OTHER_LDFLAGS 厂商供应'})
                        tokens = shlex.split(text)
                        frameworks = {tokens[i + 1] for i, token in enumerate(tokens[:-1]) if token in ['-framework', '-weak_framework']}
                        if frameworks - known - SYSTEM_FRAMEWORKS or '$' in text.replace('$(inherited)', '').replace('${inherited}', ''):
                            raise ValueError('不能证明 OTHER_LDFLAGS 框架或变量的供应闭包')
                        if any(t.endswith(('.a', '.framework', '.xcframework')) for t in tokens):
                            raise ValueError('不能证明 OTHER_LDFLAGS 二进制路径的供应闭包')
                        if any(t.startswith('-l') and t not in ['-lc++', '-lz', '-lsqlite3', '-liconv', '-lresolv', '-lxml2', '-lc++abi', '-lobjc'] for t in tokens):
                            raise ValueError('不能证明 OTHER_LDFLAGS 库的供应闭包，请先统一供应')
                ref = self.objects.get(config_id, {}).get('baseConfigurationReference')
                config = self.file_reference(ref) if ref else None
                if config and config.is_file() and ('Pods' not in config.parts or '#include' in config.read_text()):
                    raise ValueError('不能证明自定义 xcconfig 的供应闭包，请先审计或统一供应')
                if config and config.is_file() and 'Pods' in config.parts:
                    text = config.read_text()
                    for name in names:
                        if re.search(r'(?<![A-Za-z0-9_])' + re.escape(name) + r'(?![A-Za-z0-9_])', text):
                            result.append({'target': target, 'name': name})
                    flags = [line.split('=', 1)[1] for line in text.splitlines() if line.startswith('OTHER_LDFLAGS') and '=' in line]
                    for flag in flags:
                        tokens = shlex.split(flag)
                        frameworks = {tokens[i + 1] for i, token in enumerate(tokens[:-1]) if token in ['-framework', '-weak_framework']}
                        if frameworks - known - SYSTEM_FRAMEWORKS:
                            raise ValueError('不能证明 Pods 包装库的供应闭包，请先审计或统一供应')
                        if any(t.startswith('-l') and t[2:] not in known | {'c++', 'z', 'sqlite3', 'iconv', 'resolv', 'xml2', 'c++abi', 'objc'} for t in tokens):
                            raise ValueError('不能证明 Pods 静态包装库的供应闭包，请先审计或统一供应')
        return result


def patch_project(project, state, package_path, phases):
    original = project.objects
    objects = copy.deepcopy(original)
    owned_before = state.get('objects', {})
    for key, value in owned_before.items():
        if original.get(key) != value:
            raise ValueError('受管工程对象已被外部修改：' + key)
    for key, item in objects.items():
        url = item.get('repositoryURL', '')
        if item.get('isa') == 'XCRemoteSwiftPackageReference' and any(canonical_url(url).endswith('/' + x.lower() + '-spm') for x in ['XAdFunteeSDKAd', 'XAdQMAd', 'XAdSigmobAd']):
            raise ValueError('已存在非受管适配器仓库依赖，请先统一版本和提供方：' + url)
    # 非受管聚合包可能通过传递依赖提供同名适配器，不能无证据叠加另一份。
    for key, item in objects.items():
        if key not in owned_before and item.get('isa') == 'XCSwiftPackageProductDependency' and item.get('productName', '').startswith(('XAdFunteeSDKAd', 'XAdQMAd', 'XAdSigmobAd', 'WangMaiFuntee', 'WangMaiQM', 'WangMaiSigmob')):
            raise ValueError('已存在非受管适配器产品，请先迁移：' + item['productName'])
    owned_after = {}

    def put(key, value):
        if key in original and key not in owned_before:
            raise ValueError('工程对象 ID 冲突：' + key)
        objects[key] = value
        owned_after[key] = value

    package_id = object_id('package')
    if package_path:
        put(package_id, {'isa': 'XCLocalSwiftPackageReference', 'relativePath': package_path})
    project_object = objects[project.project_id]
    refs = [key for key in project_object.get('packageReferences', []) if key not in owned_before]
    if package_path:
        refs.append(package_id)
    project_object['packageReferences'] = refs
    for target, selection in state['targets'].items():
        if target not in project.targets:
            raise ValueError('已配置 Target 不再存在，请先图外恢复：' + target)
        app = objects[target]
        app['packageProductDependencies'] = [key for key in app.get('packageProductDependencies', []) if key not in owned_before]
        framework_ids = [key for key in app.get('buildPhases', []) if objects[key].get('isa') == 'PBXFrameworksBuildPhase']
        if len(framework_ids) != 1:
            raise ValueError('App 必须有唯一的 Frameworks 阶段')
        framework = objects[framework_ids[0]]
        framework['files'] = [key for key in framework.get('files', []) if key not in owned_before]
        for channel in sorted(selection['channels']):
            if channel not in WRAPPERS:
                raise ValueError('渠道未知：' + channel)
            product_id = object_id(target + ':' + channel + ':product')
            build_id = object_id(target + ':' + channel + ':build')
            put(product_id, {'isa': 'XCSwiftPackageProductDependency', 'package': package_id, 'productName': WRAPPERS[channel]})
            put(build_id, {'isa': 'PBXBuildFile', 'productRef': product_id})
            app['packageProductDependencies'].append(product_id)
            framework['files'].append(build_id)
        phase = phases[target]
        phase_id = object_id(target + ':resources')
        # 唯一旧统一资源阶段在首次升级时由新的完整配置替代，引用不保留第二份。
        old_resource_ids = [key for key in app.get('buildPhases', []) if objects[key].get('isa') == 'PBXShellScriptBuildPhase' and objects[key].get('name') == 'XAdSPM 自动资源']
        if any(key not in owned_before and 'XAD_SPM_RESOURCES' not in objects[key].get('shellScript', '') for key in old_resource_ids):
            raise ValueError('同名资源阶段不属于旺脉，拒绝覆盖')
        app['buildPhases'] = [key for key in app['buildPhases'] if key not in old_resource_ids]
        put(phase_id, {'isa': 'PBXShellScriptBuildPhase', 'buildActionMask': '2147483647', 'files': [],
                       'inputPaths': [], 'outputPaths': [], 'inputFileListPaths': [phase['inputs']], 'outputFileListPaths': [phase['outputs']],
                       'name': 'XAdSPM 自动资源', 'shellPath': '/bin/sh', 'shellScript': phase['script'],
                       'alwaysOutOfDate': '1', 'showEnvVarsInLog': '0', 'runOnlyForDeploymentPostprocessing': '0'})
        app['buildPhases'].append(phase_id)
        for key in objects[app['buildConfigurationList']]['buildConfigurations']:
            settings = objects[key]['buildSettings']
            flags = settings.get('OTHER_LDFLAGS', ['$(inherited)'])
            flags = shlex.split(flags) if isinstance(flags, str) else list(flags)
            if '-ObjC' not in flags:
                flags.append('-ObjC')
            settings['OTHER_LDFLAGS'] = flags
    for key in owned_before:
        if key not in owned_after:
            objects.pop(key, None)
    return render_objects(project, objects), owned_after


def render_objects(project, objects):
    original = project.objects
    edits, additions = [], []
    nodes = project.node.members['objects']
    for key, value in objects.items():
        if key in original:
            if original[key] != value:
                node = nodes.members[key]
                edits.append((node.start, node.end, render(value)))
        else:
            additions.append(json.dumps(key) + ' = ' + render(value) + ';\n')
    # 删除的自有对象保留空闲节点会引起Xcode产品歧义；按精确键区间删除。
    for key in original.keys() - objects.keys():
        start, end = nodes.key_spans[key]
        edits.append((start, end, ''))
    if additions:
        edits.append((nodes.end - 1, nodes.end - 1, '\n' + ''.join(additions)))
    text = project.text
    for start, end, value in sorted(edits, reverse=True):
        text = text[:start] + value + text[end:]
    parse_project(text)
    return text
