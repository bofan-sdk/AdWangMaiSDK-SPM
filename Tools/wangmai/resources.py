import hashlib
import inspect
import json
import os
from pathlib import Path
import shutil

from integrate import _digest, sync_resources


def run_resources(spec, products, app):
    """构建期单一资源执行者；不联网、不修改依赖，不清理 host 供应。"""
    products, app = Path(products).resolve(), Path(app).resolve()
    marker = app / '.xad-spm-resources.json'
    if marker.is_symlink():
        raise ValueError('资源标记不能是符号链接')
    old = json.loads(marker.read_text()) if marker.exists() else {}
    effective_owned = set(old.get('managed', {})) | set(old.get('pending', {}).get('managed', {}))
    if spec.get('enforceOwnershipHandover') and effective_owned - {r['name'] for r in spec['resources']}:
        raise ValueError('旧输出仍有已交接的受管资源，请执行 Product > Clean Build Folder 或使用新构建输出')
    previous_signature = old.get('integrationSignature')
    forbidden = spec.get('cleanSignatures')
    unsafe = (forbidden is None or spec.get('cleanAny')) and previous_signature != spec['signature']
    unsafe = unsafe or (forbidden is not None and previous_signature != spec['signature'] and previous_signature in forbidden)
    if spec.get('requiresClean') and marker.exists() and unsafe:
        raise ValueError('资源供应已交接，请执行 Product > Clean Build Folder 或使用新构建输出，不能沿用历史清理')
    groups = {}
    for resource in spec['resources']:
        wrapper, name = resource['wrapperBundle'], resource['name']
        if Path(wrapper).name != wrapper or Path(name).name != name or not name.endswith('.bundle'):
            raise ValueError('资源名称不合法')
        source = products / wrapper / name
        if not source.is_dir() or source.is_symlink() or not source.resolve().is_relative_to(products):
            raise ValueError('所选 Package 资源尚未生成：' + str(source))
        actual = {}
        for path in [source, *sorted(source.rglob('*'))]:
            if path.name == '.DS_Store':
                continue
            if path.is_symlink():
                raise ValueError('资源文件不能是符号链接')
            key = '.' if path == source else path.relative_to(source).as_posix()
            actual[key] = ('directory', None) if path.is_dir() else ('file', hashlib.sha256(path.read_bytes()).hexdigest())
        expected = {x['path']: (x['type'], x.get('sha256')) for x in resource['entries']}
        if actual != expected:
            raise ValueError('资源文件树或内容不符合固定版本：' + name)
        groups.setdefault(wrapper, []).append(name)
    sync_resources(groups, products, app, extra={'integrationSignature': spec['signature']})


def file_lists(spec):
    products = '$(BUILT_PRODUCTS_DIR)/'
    app = '$(TARGET_BUILD_DIR)/$(UNLOCALIZED_RESOURCES_FOLDER_PATH)/'
    inputs = []
    outputs = [app + '.xad-spm-resources.json', app + '.xad-spm-stage', app + '.xad-spm-stage/marker.json']
    for resource in spec['resources']:
        wrapper, name = resource['wrapperBundle'], resource['name']
        inputs.append(app + wrapper)
        for item in resource['entries']:
            suffix = '' if item['path'] == '.' else '/' + item['path']
            inputs.append(products + wrapper + '/' + name + suffix)
            for relative in [name + suffix, wrapper + '/' + name + suffix]:
                outputs.append(app + relative)
                for prefix in ['', 'previous-', 'removed-']:
                    outputs.append(app + '.xad-spm-stage/' + prefix + relative)
    return list(dict.fromkeys(inputs)), list(dict.fromkeys(outputs))


def render_script(spec):
    body = '\n\n'.join(inspect.getsource(fn) for fn in [_digest, sync_resources, run_resources])
    return ('set -eu\n/usr/bin/python3 - <<\'XAD_SPM_RESOURCES\'\n'
            'import hashlib, json, os, shutil\nfrom pathlib import Path\n' + body + '\n'
            'run_resources(' + repr(spec) + ', os.environ["BUILT_PRODUCTS_DIR"], '
            'Path(os.environ["TARGET_BUILD_DIR"]) / os.environ["UNLOCALIZED_RESOURCES_FOLDER_PATH"])\n'
            'XAD_SPM_RESOURCES\n')
