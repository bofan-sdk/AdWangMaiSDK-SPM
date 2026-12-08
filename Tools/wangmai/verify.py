import json
from pathlib import Path
import re
import subprocess
import shlex

from .catalog import load_catalog, validate_host
from .common import atomic_write, file_hash, fingerprint, generation_files, json_text, no_symlinks, read_json, relative_path, release_files
from .project import Project, canonical_url, object_id
from .transaction import audit, project_lock


def native_lock_path(project):
    paths = [project.path / 'project.xcworkspace/xcshareddata/swiftpm/Package.resolved']
    if project.workspace:
        paths.insert(0, project.workspace / 'xcshareddata/swiftpm/Package.resolved')
        if not paths[0].is_file():
            raise ValueError('实际 workspace 缺少 Package.resolved，请先解析该 workspace')
    existing = [p for p in paths if p.exists()]
    if len(existing) > 1:
        raise ValueError('存在多份原生锁文件，请先确认实际 workspace 并移除竞争锁')
    if not existing:
        raise ValueError('缺少 Package.resolved，请先在 Xcode 解析包依赖')
    return no_symlinks(existing[0])


def verify(package, project_path, checkouts=None, workspace=None):
    catalog = load_catalog(package)
    project = Project(project_path, workspace)
    root = project.path.parent / 'WangMaiIntegration'
    checkout_root = Path(checkouts) if checkouts else (Path(package).parent if Path(package).parent.name == 'checkouts' else None)
    project.checkouts = checkout_root
    with project_lock(root):
        audit(root)
        state = read_json(root / 'selection.json')
        lock = read_json(root / 'adapters.lock.json')
        if not state or not lock or state.get('catalogHash') != fingerprint(catalog):
            raise ValueError('生成配置与当前目录版本不符，请重新配置')
        if state.get('detachedForUpgrade'):
            raise ValueError('渠道已为升级解除，请用新主包菜单或 restore 恢复后再验证')
        generation = project.path.parent / str(relative_path(state['generation']))
        if generation_files(generation) != state['generationFiles']:
            raise ValueError('不可变 generation 文件集合或内容被修改')
        for name, expected in state['generationFiles'].items():
            path = no_symlinks(generation / str(relative_path(name)))
            if not path.is_file() or file_hash(path) != expected:
                raise ValueError('不可变 generation 内容被修改：' + name)
        for key, value in state['objects'].items():
            if project.objects.get(key) != value:
                raise ValueError('受管工程引用被修改：' + key)
        for target, selected in state['targets'].items():
            if target not in project.targets:
                raise ValueError('受管 Target 不存在')
            from .engine import Engine
            Engine(package, project_path, workspace)._validate_core(project, target)
            references = project.targets[target].get('packageProductDependencies', [])
            app = project.targets[target]
            frameworks = [project.objects[key] for key in app.get('buildPhases', []) if project.objects[key].get('isa') == 'PBXFrameworksBuildPhase']
            if len(frameworks) != 1 or object_id(target + ':resources') not in app.get('buildPhases', []):
                raise ValueError('App 的 Frameworks 或资源阶段未关联')
            configs = project.objects[app['buildConfigurationList']]['buildConfigurations']
            for config in configs:
                flags = project.objects[config]['buildSettings'].get('OTHER_LDFLAGS', [])
                flags = shlex.split(flags) if isinstance(flags, str) else flags
                if '-ObjC' not in flags:
                    raise ValueError('所选 Target 缺少必要的 -ObjC 链接设置')
            for channel in selected['channels']:
                if object_id(target + ':' + channel + ':product') not in references:
                    raise ValueError('App 未关联所选渠道产品：' + channel)
                if object_id(target + ':' + channel + ':build') not in frameworks[0].get('files', []):
                    raise ValueError('Frameworks 阶段没有链接所选渠道：' + channel)
        if any(t['channels'] for t in state['targets'].values()) and object_id('package') not in project.objects[project.project_id].get('packageReferences', []):
            raise ValueError('工程未关联生成的本地包')
        path = native_lock_path(project)
        value = json.loads(path.read_text())
        raw_pins = value.get('pins', value.get('object', {}).get('pins', []))
        pins = {}
        for pin in raw_pins:
            url = canonical_url(pin.get('location', pin.get('repositoryURL', '')))
            if url in pins:
                raise ValueError('原生锁中存在重复仓库')
            pins[url] = pin
        requested = [(catalog['core'], '8.2.4')]
        channels = {c['id']: c for c in catalog['channels']}
        union = {}
        for target, selected in state['targets'].items():
            for key, choice in selected['channels'].items():
                union[key] = choice
                present = project.existing_vendors(channels[key])
                if choice['mode'] == 'managed' and present:
                    raise ValueError('managed 存在额外厂商供应，请重新配置：' + key)
                if choice['mode'] == 'host':
                    provider = Path(choice['providerRoot'])
                    if choice.get('providerCheckout') and checkout_root:
                        provider = checkout_root / str(relative_path(choice['providerCheckout']))
                    if not provider.is_absolute():
                        provider = project.path.parent / provider
                    evidence = validate_host(channels[key], provider, project.provider_evidence(channels[key], provider, target))
                    if evidence != choice['evidence']:
                        raise ValueError('宿主 SDK 内容或供应发生变化，请重新配置：' + key)
        for key, choice in union.items():
            item = dict(channels[key][choice['mode']])
            item['url'] = channels[key]['url']
            requested.append((item, item['version']))
        expected_urls = {canonical_url(item['url']) for item, _ in requested}
        for channel in catalog['channels']:
            url = canonical_url(channel['url'])
            if url in pins and url not in expected_urls:
                raise ValueError('原生锁仍包含未选旺脉渠道，请重新解析')
        checkout_root = Path(checkouts) if checkouts else None
        if checkout_root is None:
            source = Path(package)
            if source.parent.name == 'checkouts':
                checkout_root = source.parent
        if checkout_root is None or not checkout_root.is_dir():
            raise ValueError('请用 --checkouts 指定 Xcode SourcePackages/checkouts 目录以核对真实制品')
        revisions = {}
        for item, version in requested:
            url = canonical_url(item['url'])
            pin = pins.get(url)
            if not pin or pin.get('state', {}).get('version') != version:
                raise ValueError('原生锁的仓库版本不符：' + item['url'] + '，期望 ' + version)
            revision = pin['state'].get('revision', '')
            if not re.fullmatch('[0-9a-f]{40,64}', revision):
                raise ValueError('原生 revision 无效')
            expected_revision = item.get('revision') or lock.get('revisions', {}).get(url)
            expected_revision = expected_revision or lock.get('revisionHistory', {}).get(url, {}).get(version)
            if expected_revision and revision != expected_revision:
                raise ValueError('同一版本的 revision 发生变化，拒绝移动 tag：' + item['url'])
            identity = item['url'].rsplit('/', 1)[-1].removesuffix('.git').lower()
            candidates = [p for p in checkout_root.iterdir() if p.is_dir() and p.name.lower() == identity]
            if len(candidates) != 1:
                raise ValueError('不能唯一定位实际检出：' + identity)
            source = no_symlinks(candidates[0])
            if url == canonical_url(catalog['core']['url']) and read_json(source / 'SPMComponents.json') != catalog:
                raise ValueError('实际主包组件目录与受信目录不一致')
            if release_files(source) != item.get('files', {}):
                raise ValueError('已解析制品文件集合或内容不匹配当前拆分版本：' + identity)
            result = subprocess.run(['git', 'rev-parse', '--verify', 'HEAD'], cwd=source, text=True,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
            if result.returncode or result.stdout.strip() != revision:
                raise ValueError('实际检出提交与原生 revision 不符：' + identity)
            dirty = subprocess.run(['git', 'status', '--porcelain=v1', '-z', '--untracked-files=all'], cwd=source,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
            if dirty.returncode:
                raise ValueError('无法核对实际检出工作树')
            for record in dirty.stdout.decode().split('\x00'):
                changed = record[3:] if len(record) >= 3 else ''
                if changed in item.get('files', {}) or changed.startswith(('Binaries/', 'Sources/', 'Tools/', 'Plugins/')):
                    raise ValueError('已解析制品的受管文件存在未提交修改，不能冒充原生 revision：' + identity)
            for name, digest in item.get('files', {}).items():
                file = no_symlinks(source / str(relative_path(name)))
                if not file.is_file() or file_hash(file) != digest:
                    raise ValueError('已解析制品不匹配当前拆分版本：' + identity + '/' + name + '；请核对 8.2.4 是否仍为旧全量 tag')
            revisions[url] = revision
        history = lock.get('revisionHistory', {})
        for item, version in requested:
            url = canonical_url(item['url'])
            history.setdefault(url, {})[version] = revisions[url]
        lock.update(status='verified', revisions=revisions, revisionHistory=history, nativeLock=str(path), nativeLockSHA256=file_hash(path))
        atomic_write(root / 'adapters.lock.json', json_text(lock))
        return {'status': 'verified', 'nativeLock': str(path), 'revisions': revisions, 'generation': state['generation']}
