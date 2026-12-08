import json
import os
from pathlib import Path
import plistlib
import re
import subprocess

from .common import component_name, file_hash, file_tree, fingerprint, no_symlinks, relative_path


def load_catalog(root):
    root = Path(root)
    path = root if root.is_file() else root / 'SPMComponents.json'
    value = json.loads(path.read_text())
    if value.get('schemaVersion') != 2 or value.get('core', {}).get('version') != '8.2.4':
        raise ValueError('组件目录格式或主包版本不兼容')
    if value['core'].get('url') != 'https://github.com/bofan-sdk/AdWangMaiSDK-SPM.git':
        raise ValueError('主包仓库地址不匹配')
    ids = set()
    for resource in value.get('coreResources', []):
        validate_resource(resource)
    for channel in value.get('channels', []):
        key = component_name(channel['id'])
        if key in ids:
            raise ValueError('渠道重复：' + key)
        ids.add(key)
        if not channel['url'].startswith('https://github.com/bofan-sdk/') or not channel['url'].endswith('.git'):
            raise ValueError('适配器仓库地址不合法')
        for mode in ['managed', 'host']:
            item = channel[mode]
            expected = '8.2.4' if mode == 'managed' else '8.2.4-host.1'
            if item.get('version') != expected or not item.get('layoutPrepared'):
                raise ValueError('组件版本尚未准备：' + key + '/' + mode)
            component_name(item['product'])
            for resource in item.get('resources', []):
                validate_resource(resource)
        if channel['host'].get('resources'):
            raise ValueError('host 清单不能包含厂商资源')
    if not ids:
        raise ValueError('目录没有可选渠道')
    return value


def validate_resource(resource):
    component_name(resource['name'], '.bundle')
    component_name(resource.get('wrapperBundle', 'missing.bundle'), '.bundle')
    entries = resource.get('entries', [])
    if not entries:
        raise ValueError('资源缺少逐文件清单：' + resource['name'])
    seen = set()
    for entry in entries:
        path = str(relative_path(entry['path']))
        if path in seen or entry['type'] not in ['file', 'directory']:
            raise ValueError('资源路径重复或类型无效')
        seen.add(path)
        if entry['type'] == 'file' and not re.fullmatch('[0-9a-f]{64}', entry.get('sha256', '')):
            raise ValueError('资源摘要无效')


def symbols(binary, undefined=False, arch=None):
    args = ['/usr/bin/nm', *(['-arch', arch] if arch else []), '-u' if undefined else '-gU', str(binary)]
    result = subprocess.run(args, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
    if result.returncode:
        raise ValueError('无法读取 SDK 符号：' + str(binary) + '\n' + result.stderr[-1000:])
    return {line.split()[-1] for line in result.stdout.splitlines()
            if line.split() and line.split()[-1].startswith('_') and not line.endswith(':')}


def check_binary_platform(binary, expected, architectures):
    result = subprocess.run(['/usr/bin/lipo', '-archs', str(binary)], text=True, capture_output=True, timeout=20)
    if result.returncode or set(result.stdout.split()) != set(architectures):
        raise ValueError('SDK 实际二进制架构与 XCFramework 声明不一致')
    for arch in architectures:
        result = subprocess.run(['/usr/bin/otool', '-arch', arch, '-l', str(binary)], text=True, capture_output=True, timeout=30)
        if result.returncode:
            raise ValueError('无法验证 SDK 实际 Mach-O 平台')
        platforms = set(re.findall(r'^\s*platform\s+(\S+)', result.stdout, re.M))
        allowed = {'2', 'IOS'} if expected == 'device' else {'7', 'IOSSIMULATOR'}
        # 旧格式只可在明确的 iOS device/Intel simulator 架构中识别。
        old = 'LC_VERSION_MIN_IPHONEOS' in result.stdout and ((expected == 'device' and arch == 'arm64') or (expected == 'simulator' and arch in ['x86_64', 'i386']))
        if (platforms and not platforms.issubset(allowed)) or (not platforms and not old):
            raise ValueError('SDK 实际 Mach-O 平台不兼容：' + arch + '/' + expected)


def artifact_slices(path, name):
    """读取显式的 XCFramework／Framework／静态库，不执行包内脚本。"""
    path = no_symlinks(path)
    if path.suffix == '.xcframework':
        data = plistlib.loads((path / 'Info.plist').read_bytes())
        slices = []
        for item in data.get('AvailableLibraries', []):
            if item.get('SupportedPlatform') != 'ios':
                continue
            folder = path / str(relative_path(item['LibraryIdentifier']))
            library = folder / str(relative_path(item['LibraryPath']))
            headers = folder / str(relative_path(item.get('HeadersPath', 'Headers')))
            if library.suffix == '.framework':
                headers = library / 'Headers'
                library = library / name
            if not library.is_file() or not headers.is_dir():
                raise ValueError('SDK 切片或头文件缺失：' + str(folder))
            key = 'simulator' if item.get('SupportedPlatformVariant') == 'simulator' else 'device'
            check_binary_platform(library, key, item.get('SupportedArchitectures', []))
            slices.append({'platform': key, 'architectures': sorted(item.get('SupportedArchitectures', [])),
                           'binary': library, 'headers': headers})
        if not slices:
            raise ValueError('SDK 没有 iOS 切片：' + str(path))
        return slices
    if path.suffix == '.framework':
        binary, headers = path / name, path / 'Headers'
    elif path.suffix == '.a':
        binary, headers = path, path.parent / 'Headers'
    else:
        raise ValueError('不支持的 SDK 供应形态：' + str(path))
    if not binary.is_file() or not headers.is_dir():
        raise ValueError('宿主 SDK 缺少二进制或 Headers')
    architectures = subprocess.run(['/usr/bin/lipo', '-archs', str(binary)], text=True, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, timeout=20)
    if architectures.returncode:
        raise ValueError('无法读取宿主 SDK 架构')
    # 单 Framework／静态库只在其实际支持的架构范围开放，不假定 arm64 同时属于模拟器。
    return [{'platform': 'device', 'architectures': architectures.stdout.split(), 'binary': binary, 'headers': headers}]


def header_signature(root, ignore=()):
    result = {}
    for p in sorted(Path(root).rglob('*.h')):
        if p.name in ignore:
            continue
        if p.name in result and result[p.name] != file_hash(p):
            raise ValueError('SDK 头文件存在同名不同内容：' + p.name)
        result[p.name] = file_hash(p)
    if not result:
        raise ValueError('SDK 公共头缺失')
    return result


def find_artifact(root, name):
    root = no_symlinks(root)
    names = {name + '.xcframework', name + '.framework', 'lib' + name + '.a'}
    if root.name in names:
        return root
    candidates = []
    if not root.is_dir():
        raise ValueError('SDK 路径不存在：' + str(root))
    visited = 0
    for directory, dirs, files in os.walk(root, followlinks=False):
        base = Path(directory)
        depth = len(base.relative_to(root).parts)
        dirs[:] = sorted(d for d in dirs if not d.startswith('.') and d not in ['build', 'DerivedData'] and depth < 6)
        for entry in [*dirs, *files]:
            visited += 1
            if visited > 30000:
                raise ValueError('SDK 搜索范围过大，请指定厂商目录')
            if entry in names:
                candidates.append(base / entry)
        dirs[:] = [d for d in dirs if not d.endswith(('.xcframework', '.framework', '.bundle'))]
    # 外层 XCFramework 是一个提供方，不把它内部切片当成另一个 SDK。
    preferred = [p for p in candidates if p.suffix == '.xcframework'] or candidates
    if len(preferred) != 1:
        raise ValueError(name + ' 不能唯一定位，请指定 SDK 所在目录')
    return no_symlinks(preferred[0])


def validate_host(channel, provider_root, project_evidence):
    root = no_symlinks(provider_root)
    if not project_evidence or not project_evidence.get('linked'):
        raise ValueError('没有确认 SDK 已由当前宿主 Target 接入；仅存在文件不能作为供应证明')
    result = {'provider': project_evidence, 'components': {}, 'resources': {}}
    for name, contract in channel['vendorContracts'].items():
        artifact = find_artifact(root, name)
        actual_slices = artifact_slices(artifact, name)
        evidence = []
        for expected in contract['slices']:
            matches = [s for s in actual_slices if s['platform'] == expected['platform']]
            if not matches:
                raise ValueError(name + ' 缺少已验证平台：' + expected['platform'])
            item = matches[0]
            if not set(expected['architectures']).issubset(item['architectures']):
                raise ValueError(name + ' 架构不兼容')
            headers = header_signature(item['headers'], contract.get('ignoreHeaders', []))
            if headers != expected['headers']:
                raise ValueError(name + ' 公共头与已验证版本不一致，不能证明兼容')
            if 'definedClasses' in expected and {s for s in symbols(item['binary']) if s.startswith('_OBJC_CLASS_$_')} != set(expected['definedClasses']):
                raise ValueError(name + ' 类集合与已验证切片不一致，可能夹带其他 SDK')
            for arch in expected['architectures']:
                missing = set(expected['requiredSymbols']) - symbols(item['binary'], arch=arch)
                if missing:
                    raise ValueError(name + ' 缺少适配器必需符号：' + arch + '/' + ', '.join(sorted(missing)[:8]))
            evidence.append({'platform': item['platform'], 'architectures': item['architectures'],
                             'binarySHA256': file_hash(item['binary']), 'headers': fingerprint(headers)})
        result['components'][name] = {'path': artifact.relative_to(root).as_posix(), 'slices': evidence}
    for resource in channel['managed'].get('resources', []):
        candidates = [p for p in root.rglob(resource['name']) if p.is_dir() and not any(x.startswith('.') for x in p.relative_to(root).parts)] if root.is_dir() else []
        if len(candidates) != 1 or file_tree(candidates[0]) != resource['entries']:
            raise ValueError('宿主资源缺失、重复或版本不兼容：' + resource['name'])
        if resource['name'] not in project_evidence.get('resources', []):
            raise ValueError('宿主没有确认负责资源：' + resource['name'])
        result['resources'][resource['name']] = candidates[0].relative_to(root).as_posix()
    return result
