import contextlib
import ctypes
import fcntl
import hashlib
import os
from pathlib import Path
import uuid

from .common import atomic_write, file_hash, json_text, no_symlinks, read_json


class Operation:
    def __init__(self):
        self.id = uuid.uuid4().hex
        self.cancelled = False
        self.committing = False
        self.parent_pid = None
        self.cancellation_check = None

    def check(self):
        if self.cancellation_check is not None and self.cancellation_check():
            self.cancelled = True
        if self.parent_pid is not None and os.getppid() != self.parent_pid:
            self.cancelled = True
        if self.cancelled and not self.committing:
            raise InterruptedError('配置已取消，未修改工程')


@contextlib.contextmanager
def project_lock(root):
    root = no_symlinks(root)
    directory = no_symlinks(root / '.locks')
    directory.mkdir(parents=True, exist_ok=True)
    path = no_symlinks(directory / 'project.lock')
    fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise ValueError('另一个配置或恢复操作正在运行') from error
        yield
    finally:
        os.close(fd)


def _swap(a, b):
    """Darwin 原子交换两个名称，实际原文件保留在事务目录。"""
    a, b = no_symlinks(a), no_symlinks(b)
    if a.stat().st_dev != b.stat().st_dev:
        raise ValueError('工程和事务必须在同一文件系统')
    library = ctypes.CDLL(None, use_errno=True)
    function = getattr(library, 'renameatx_np', None)
    if function is None:
        raise ValueError('当前系统不支持原子工程交换；请在 macOS 运行')
    function.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    function.restype = ctypes.c_int
    if function(-2, os.fsencode(a), -2, os.fsencode(b), 0x00000002) != 0:
        number = ctypes.get_errno()
        raise OSError(number, os.strerror(number))


def _control(root, name, value):
    path = root / name
    if value is None:
        no_symlinks(path)
        if path.exists():
            path.unlink()
    else:
        atomic_write(path, value if name == 'Tools/wangmai.py' else json_text(value))


def _read_control(root, name):
    if name == 'Tools/wangmai.py':
        path = no_symlinks(root / name)
        return path.read_text() if path.is_file() else None
    return read_json(root / name)


def _save(journal):
    atomic_write(Path(journal['original']).parent / 'journal.json', json_text(journal))


def audit(root):
    root = no_symlinks(root)
    for path in sorted((root / '.transactions').glob('*/journal.json')):
        journal = read_json(path)
        if journal.get('schema') != 1:
            raise ValueError('事务格式不支持，保留原件并停止')
        original = no_symlinks(journal['original'])
        if original.parent != path.parent:
            raise ValueError('事务原件路径异常')
        status = journal['status']
        if status in ['complete', 'rolledBack']:
            if not original.is_file() or file_hash(original) != journal['retainedHash']:
                raise ValueError('工程实际原件有外部晚到写入；请用 recover 保留或恢复：' + journal['id'])
        else:
            raise ValueError('存在未完成或冲突事务，请先 recover：' + journal['id'])


def commit(root, project, expected, desired, selection, lock, hook=None, operation=None, locked=False, extra_after=None):
    root, project = no_symlinks(root), no_symlinks(project)
    operation = operation or Operation()
    operation.check()
    if not project.is_relative_to(root.parent):
        raise ValueError('工程不属于此管理根目录')
    if not locked:
        with project_lock(root):
            return commit(root, project, expected, desired, selection, lock, hook, operation, True, extra_after)
    audit(root)
    if project.read_text() != expected:
        raise ValueError('工程被外部修改，配置未提交')
    directory = no_symlinks(root / '.transactions' / operation.id)
    directory.mkdir(parents=True, exist_ok=False)
    original = directory / 'project-original.pbxproj'
    atomic_write(original, desired)
    journal = {'schema': 1, 'id': operation.id, 'status': 'prepared', 'project': str(project), 'original': str(original),
               'oldHash': hashlib.sha256(expected.encode()).hexdigest(), 'newHash': file_hash(original),
               'oldInode': project.stat().st_ino, 'candidateInode': original.stat().st_ino,
               'before': {name: read_json(root / name) for name in ['selection.json', 'adapters.lock.json']},
               'after': {'selection.json': selection, 'adapters.lock.json': lock}}
    journal['before']['upgrade-selection.json'] = read_json(root / 'upgrade-selection.json')
    journal['after']['upgrade-selection.json'] = journal['before']['upgrade-selection.json']
    journal['before']['Tools/wangmai.py'] = _read_control(root, 'Tools/wangmai.py')
    journal['after']['Tools/wangmai.py'] = journal['before']['Tools/wangmai.py']
    if extra_after:
        if not set(extra_after).issubset({'upgrade-selection.json', 'Tools/wangmai.py'}):
            raise ValueError('事务附加控制文件不受支持')
        journal['after'].update(extra_after)
    _save(journal)
    try:
        if hook:
            hook('prepared')
        operation.check()
        if project.read_text() != expected:
            journal['status'] = 'aborted'
            journal['retainedHash'] = file_hash(original)
            _save(journal)
            raise ValueError('提交前工程被外部修改，保留旧工程')
        if hook:
            hook('before_swap')
        operation.check()
    except InterruptedError:
        # 未交换时取消是已终结操作，下次菜单不需要人工恢复。
        journal['status'] = 'rolledBack'
        journal['retainedHash'] = file_hash(original)
        _save(journal)
        raise
    operation.committing = True
    try:
        # 最后取消检查后进入提交；图变更前安装可独立运行的恢复入口。
        _control(root, 'Tools/wangmai.py', journal['after']['Tools/wangmai.py'])
        _swap(project, original)
        journal['status'] = 'swapped'
        journal['retainedHash'] = file_hash(original)
        _save(journal)
        if journal['retainedHash'] != journal['oldHash'] or file_hash(project) != journal['newHash']:
            journal['status'] = 'conflict'
            _save(journal)
            raise ValueError('实际工程原件存在外部写入，双方内容已保留，请 recover')
        if hook:
            hook('after_swap')
        for name, value in journal['after'].items():
            _control(root, name, value)
            if hook:
                hook('saved:' + name)
        if file_hash(original) != journal['retainedHash'] or file_hash(project) != journal['newHash']:
            journal['status'] = 'conflict'
            _save(journal)
            raise ValueError('提交中检测到外部工程修改，原件已保留')
        journal['status'] = 'complete'
        _save(journal)
        if hook:
            hook('complete')
        return journal
    finally:
        operation.committing = False


def _valid_control(name, current, expected):
    if current == expected:
        return True
    if name == 'adapters.lock.json' and isinstance(current, dict) and isinstance(expected, dict):
        mutable = {'status', 'revisions', 'revisionHistory', 'nativeLock', 'nativeLockSHA256'}
        return {k: v for k, v in current.items() if k not in mutable} == {k: v for k, v in expected.items() if k not in mutable}
    return False


def recover(root, operation_id, action, hook=None):
    root = no_symlinks(root)
    if not isinstance(operation_id, str) or not operation_id.isalnum():
        raise ValueError('事务 ID 不合法')
    with project_lock(root):
        path = root / '.transactions' / operation_id / 'journal.json'
        journal = read_json(path)
        if not journal or journal.get('schema') != 1:
            raise ValueError('事务不存在或格式不支持')
        project, original = no_symlinks(journal['project']), no_symlinks(journal['original'])
        if original.parent != path.parent or not project.is_relative_to(root.parent):
            raise ValueError('事务路径超出管理范围')
        if action not in ['finish', 'rollback']:
            raise ValueError('恢复动作必须是 finish 或 rollback')
        # 完成后的 finish 只确认并保留归档晚写，不回退活动工程/已验证锁/后续事务。
        if (journal['status'] == 'complete' and action == 'finish') or (journal['status'] == 'rolledBack' and action == 'rollback'):
            journal['retainedHash'] = file_hash(original)
            _save(journal)
            return journal
        recovery = journal.get('recovery')
        if recovery and recovery['action'] != action:
            raise ValueError('恢复操作已开始，请先重试同一动作完成')
        if recovery is None:
            current, retained = file_hash(project), file_hash(original)
            not_swapped = original.stat().st_ino == journal.get('candidateInode')
            if action == 'rollback' and journal['status'] in ['prepared', 'aborted'] and not_swapped and retained == journal['newHash']:
                for name, value in journal['before'].items():
                    now = _read_control(root, name)
                    if not any(_valid_control(name, now, expected) for expected in [value, journal['after'][name]]):
                        raise ValueError('提交前恢复配置有外部修改，拒绝覆盖')
                    _control(root, name, value)
                journal['status'] = 'rolledBack'
                journal['retainedHash'] = retained
                _save(journal)
                return journal
            if current != journal['newHash'] or (action == 'finish' and retained != journal['oldHash']):
                raise ValueError('检测到外部编辑，不能自动恢复；请合并保留的原件')
            controls = {name: _read_control(root, name) for name in journal['before']}
            for name, value in controls.items():
                if not any(_valid_control(name, value, expected) for expected in [journal['before'][name], journal['after'][name]]):
                    raise ValueError('受管配置有外部修改，拒绝覆盖')
            recovery = {'action': action, 'activeHash': current, 'retainedHash': retained,
                        'activeInode': project.stat().st_ino, 'retainedInode': original.stat().st_ino,
                        'controlsBefore': controls, 'controlsAfter': journal['before'] if action == 'rollback' else journal['after']}
            journal.update(status='recovering', recovery=recovery)
            _save(journal)
        if action == 'rollback':
            if project.stat().st_ino == recovery['activeInode'] and original.stat().st_ino == recovery['retainedInode']:
                if file_hash(project) != recovery['activeHash'] or file_hash(original) != recovery['retainedHash']:
                    raise ValueError('恢复交换前检测到外部编辑')
                _swap(project, original)
            elif not (project.stat().st_ino == recovery['retainedInode'] and original.stat().st_ino == recovery['activeInode']):
                raise ValueError('恢复原件身份改变，拒绝覆盖')
            if file_hash(project) != recovery['retainedHash'] or file_hash(original) != recovery['activeHash']:
                raise ValueError('恢复交换后检测到外部编辑')
            if hook:
                hook('after_swap')
        elif file_hash(project) != recovery['activeHash'] or file_hash(original) != recovery['retainedHash']:
            raise ValueError('恢复期间工程有外部修改')
        for name, value in recovery['controlsAfter'].items():
            if _read_control(root, name) not in [recovery['controlsBefore'][name], value]:
                raise ValueError('恢复期间配置有外部修改')
            _control(root, name, value)
            if hook:
                hook('saved:' + name)
        journal['status'] = 'rolledBack' if action == 'rollback' else 'complete'
        journal.pop('recovery', None)
        journal['retainedHash'] = file_hash(original)
        _save(journal)
        return journal
