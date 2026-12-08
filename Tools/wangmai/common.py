import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import tempfile


def json_text(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n'


def fingerprint(value):
    return hashlib.sha256(json_text(value).encode()).hexdigest()


def file_hash(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def relative_path(value):
    if not isinstance(value, str) or not value or any(c in value for c in '\x00\r\n'):
        raise ValueError('路径为空或含控制字符')
    path = PurePosixPath(value)
    if path.is_absolute() or '..' in path.parts or '\\' in value:
        raise ValueError('路径不能超出管理目录：' + value)
    return path


def component_name(value, suffix=''):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.+-]*', value) or (suffix and not value.endswith(suffix)):
        raise ValueError('组件名称不合法：' + str(value))
    return value


def no_symlinks(path):
    path = Path(path).absolute()
    # macOS 的系统 /var、/tmp 是固定别名，先归一；用户目录内的链接仍拒绝。
    for alias, actual in [('/var', '/private/var'), ('/tmp', '/private/tmp')]:
        if (str(path) == alias or str(path).startswith(alias + '/')) and Path(alias).resolve() == Path(actual):
            path = Path(actual) / path.relative_to(alias)
    if any(p.is_symlink() for p in [path, *path.parents]):
        raise ValueError('管理路径不能包含符号链接：' + str(path))
    return path


def atomic_write(path, data):
    path = no_symlinks(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, str):
        data = data.encode()
    if path.exists() and path.read_bytes() == data:
        return
    fd, temporary = tempfile.mkstemp(prefix='.wangmai-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if Path(temporary).exists():
            Path(temporary).unlink()


def read_json(path, default=None):
    path = no_symlinks(path)
    return json.loads(path.read_text()) if path.exists() else default


def file_tree(root):
    root = no_symlinks(root)
    if not root.is_dir():
        raise ValueError('缺少组件目录：' + str(root))
    result = []
    for p in [root, *sorted(root.rglob('*'))]:
        if p.name == '.DS_Store':
            continue
        if p.is_symlink():
            raise ValueError('组件文件不能是符号链接：' + str(p))
        item = {'path': '.' if p == root else p.relative_to(root).as_posix(),
                'type': 'directory' if p.is_dir() else 'file'}
        if p.is_file():
            item.update(sha256=file_hash(p), size=p.stat().st_size)
        result.append(item)
    return result


def release_files(root):
    """固定影响编译与运行的文件，不递归包含目录本身，避免自引用。"""
    root = Path(root)
    result = {}
    for path in sorted(root.glob('Package*.swift')):
        result[path.name] = file_hash(path)
    if (root / 'SPMIntegration.json').is_file():
        result['SPMIntegration.json'] = file_hash(root / 'SPMIntegration.json')
    for name in ['Binaries', 'Sources', 'Plugins', 'Tools']:
        directory = root / name
        if not directory.is_dir():
            continue
        for p in sorted(directory.rglob('*')):
            if p.is_file() and not any(x in ['.DS_Store', '__pycache__'] for x in p.relative_to(root).parts):
                if p.is_symlink():
                    raise ValueError('发行文件不能是符号链接：' + str(p))
                result[p.relative_to(root).as_posix()] = file_hash(p)
    return result


def generation_files(root):
    result = {}
    for path in Path(root).rglob('*'):
        if path.is_symlink():
            raise ValueError('不可变 generation 不能包含符号链接')
        if path.is_file() and not any(p in ['__pycache__', '.DS_Store'] for p in path.relative_to(root).parts):
            result[path.relative_to(root).as_posix()] = file_hash(path)
    return result
