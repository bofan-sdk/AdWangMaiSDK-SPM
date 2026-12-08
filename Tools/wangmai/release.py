import json
from pathlib import Path
import shutil

from .catalog import artifact_slices, header_signature, symbols
from .common import atomic_write, file_tree, json_text, release_files


def adapter_definitions(core, root, product, integration):
    slices = artifact_slices(root / 'Binaries' / (product + '.xcframework'), product)
    defined = set().union(*(symbols(item['binary']) for item in slices))
    classes = {name for name in defined if name.startswith(('_OBJC_CLASS_$_', '_OBJC_METACLASS_$_'))}
    for name in ['AdWangMaiSDK', *integration['vendorBinaries']]:
        owner = core if name == 'AdWangMaiSDK' else root
        dependency = set().union(*(symbols(item['binary']) for item in artifact_slices(owner / 'Binaries' / (name + '.xcframework'), name)))
        overlap = classes & dependency
        if overlap:
            raise ValueError(product + ' 夹带主包或厂商类，不能作为纯适配器发行：' + ', '.join(sorted(overlap)[:8]))
    return slices, defined


def export_host_packages(core, output):
    core, output = Path(core), Path(output)
    if output.exists():
        raise FileExistsError('拒绝覆盖已有导出目录：' + str(output))
    channels = json.loads((core / 'SPMComponents.json').read_text())['channels']
    # 全部预检通过后再写导出，避免把静态合入厂商的二进制误称为host版本。
    for channel in channels:
        product = channel['managed']['product']
        source = core.parent / (product + '-SPM')
        adapter_definitions(core, source, product, json.loads((source / 'SPMIntegration.json').read_text()))
    outputs = []
    for channel in channels:
        product = channel['managed']['product']
        source = core.parent / (product + '-SPM')
        template = source / 'HostVariant'
        if not template.is_dir():
            raise ValueError('host 模板尚未生成：' + str(template))
        destination = output / (product + '-SPM')
        destination.mkdir(parents=True)
        (destination / 'Binaries').mkdir()
        shutil.copytree(source / 'Binaries' / (product + '.xcframework'), destination / 'Binaries' / (product + '.xcframework'))
        shutil.copytree(template / 'Sources', destination / 'Sources')
        shutil.copy2(template / 'Package.swift.template', destination / 'Package.swift')
        shutil.copy2(template / 'SPMIntegration.json', destination / 'SPMIntegration.json')
        (destination / 'README.md').write_text('# ' + product + ' 仅适配器版本\n\n业务 SDK 8.2.4；同仓库发行 tag 为 8.2.4-host.1。由宿主提供完整兼容厂商 SDK 与资源。\n')
        outputs.append(destination)
    return outputs


def prepare_catalog(core):
    """从四个已存在的本地发行目录生成可验证目录及 host 模板，不发布。"""
    core = Path(core)
    value = json.loads((core / 'SPMComponents.json').read_text())
    value.update(schemaVersion=2, menuSelectionImplemented=True, status='prepared-unpublished')
    meta = json.loads((core / 'SPMIntegration.json').read_text())
    value['coreResources'] = []
    for name in meta['resources']['AdWangMaiSDKSupport']:
        source = core / 'Sources/AdWangMaiSDKSupport/Resources' / name
        value['coreResources'].append({'name': name, 'owner': 'core', 'wrapperBundle': 'AdWangMaiSDK_AdWangMaiSDKSupport.bundle', 'entries': file_tree(source)})
    value['core']['files'] = release_files(core)
    for channel in value['channels']:
        product = channel['managed']['product']
        root = core.parent / (product + '-SPM')
        integration = json.loads((root / 'SPMIntegration.json').read_text())
        adapter_slices, defined = adapter_definitions(core, root, product, integration)
        undefined = set().union(*(symbols(s['binary'], True) for s in adapter_slices))
        classes = sorted(defined)
        classes = [s for s in classes if s.startswith('_OBJC_CLASS_$_')]
        if not classes:
            raise ValueError('适配器缺少可保留的运行时类：' + product)
        support = {'XAdFunteeSDKAd': 'FunteeHostSupport', 'XAdQMAd': 'QMHostSupport', 'XAdSigmobAd': 'SigmobHostSupport'}[product]
        template = root / 'HostVariant'
        path = template / 'Sources' / support
        path.mkdir(parents=True, exist_ok=True)
        (path / 'include').mkdir(exist_ok=True)
        atomic_write(path / 'include' / (support + '.h'), '#import <Foundation/Foundation.h>\n')
        body = '#import "' + support + '.h"\n\n// 只保留本适配器定义的类；不引用厂商注入符号。\n'
        body += '#define WM_LINK(id, symbol) extern const char id __asm__(symbol); __attribute__((used)) static const void *const id##Reference = &id\n'
        body += '\n'.join('WM_LINK(wmAdapter' + str(i) + ', "' + symbol + '");' for i, symbol in enumerate(classes)) + '\n'
        atomic_write(path / (support + '.m'), body)
        manifest = ('// swift-tools-version:5.3\nimport PackageDescription\n\nlet package = Package(\n'
                    '    name: "' + product + '", platforms: [.iOS("11.0")],\n'
                    '    products: [.library(name: "' + product + 'AdapterOnly", targets: ["' + support + '"])],\n'
                    '    dependencies: [.package(url: "https://github.com/bofan-sdk/AdWangMaiSDK-SPM.git", .exact("8.2.4"))],\n'
                    '    targets: [\n'
                    '        .binaryTarget(name: "' + product + '", path: "Binaries/' + product + '.xcframework"),\n'
                    '        .target(name: "' + support + '", dependencies: ["' + product + '", .product(name: "AdWangMaiSDK", package: "AdWangMaiSDK-SPM")], publicHeadersPath: "include", linkerSettings: [.linkedFramework("Foundation"), .linkedFramework("UIKit")])\n'
                    '    ]\n)\n')
        atomic_write(template / 'Package.swift.template', manifest)
        host_meta = {'format': 2, 'package': product, 'packageVersion': '8.2.4-host.1', 'sdkVersionRaw': '8.2.4', 'mode': 'host', 'product': product + 'AdapterOnly', 'supportTarget': support, 'resources': [], 'vendorBinaries': []}
        atomic_write(template / 'SPMIntegration.json', json_text(host_meta))
        channel['host'] = {'version': '8.2.4-host.1', 'product': product + 'AdapterOnly', 'supportTarget': support, 'layoutPrepared': True, 'published': False, 'resources': []}
        channel['managed']['files'] = release_files(root)
        # host 文件摘要使用实际导出路径，不将模板名当作发行清单名。
        host_files = {'Package.swift': __import__('hashlib').sha256(manifest.encode()).hexdigest()}
        from .common import file_hash
        host_files['SPMIntegration.json'] = file_hash(template / 'SPMIntegration.json')
        for p in sorted((root / 'Binaries' / (product + '.xcframework')).rglob('*')):
            if p.is_file() and p.name != '.DS_Store':
                host_files[p.relative_to(root).as_posix()] = file_hash(p)
        for p in sorted((template / 'Sources').rglob('*')):
            if p.is_file():
                host_files[p.relative_to(template).as_posix()] = file_hash(p)
        channel['host']['files'] = host_files
        contracts = {}
        for name in integration['vendorBinaries']:
            ignore = ['OneAdSDK.h'] if name == 'OneAdSDK' else []
            slices = []
            defined_classes = set()
            for item in artifact_slices(root / 'Binaries' / (name + '.xcframework'), name):
                defined = symbols(item['binary'])
                defined_classes.update(s for s in defined if s.startswith('_OBJC_CLASS_$_'))
                slices.append({'platform': item['platform'], 'architectures': item['architectures'],
                               'headers': header_signature(item['headers'], ignore),
                               'definedClasses': sorted(s for s in defined if s.startswith('_OBJC_CLASS_$_')),
                               'requiredSymbols': sorted(undefined & defined)})
            contracts[name] = {'ignoreHeaders': ignore, 'slices': slices, 'definedClasses': sorted(defined_classes)}
        channel['vendorContracts'] = contracts
        channel['vendorResources'] = [r['name'] for r in channel['managed'].get('resources', [])]
    atomic_write(core / 'SPMComponents.json', json_text(value))
    return value
