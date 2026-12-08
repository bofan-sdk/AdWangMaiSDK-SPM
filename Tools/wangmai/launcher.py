import ctypes
import hashlib
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile
import time
from typing import Optional

from .common import atomic_write, file_hash, fingerprint, json_text, no_symlinks, read_json
from .transaction import Operation


APPLICATION_NAME = '配置旺脉SDK.app'
EXECUTABLE = Path('Contents/MacOS/WangMaiConfigurator')
SIGNATURE = Path('Contents/_CodeSignature/CodeResources')
RECEIPT_NAME = '.receipt.json'
CODESIGN_TIMEOUT = 20
CODESIGN_POLL_INTERVAL = 0.2
CODESIGN_STOP_GRACE = 0.5


class _CodesignStillRunning(ValueError):
    def __init__(self, application, action, signal_error):
        self.application = application
        detail = '（' + str(signal_error) + '）' if signal_error is not None else ''
        super().__init__('配置器' + action + '进程尚未退出' + detail + '，保留其使用的目录：' + str(application.parent))


def _python_sources(directory):
    def raise_walk_error(error):
        raise error

    sources = {}
    for root, directories, names in os.walk(directory, onerror=raise_walk_error):
        root = Path(root)
        directories[:] = [name for name in directories if name != '__pycache__']
        for name in directories:
            no_symlinks(root / name)
        for name in names:
            if name.endswith('.py'):
                path = no_symlinks(root / name)
                if not path.is_file():
                    raise ValueError('配置器 Python 源文件无效：' + str(path))
                sources[Path('Contents/Resources/Tools') / path.relative_to(directory)] = path.read_bytes()
    if Path('Contents/Resources/Tools/wangmai.py') not in sources:
        raise ValueError('缺少配置器 Python 入口 Tools/wangmai.py')
    return sources


def _stop_codesign(process, deadline, application, action):
    signal_error = None
    for send in (process.terminate, process.kill):
        if process.poll() is not None:
            return
        try:
            send()
        except OSError as error:
            signal_error = error
            continue
        try:
            process.wait(timeout=CODESIGN_STOP_GRACE)
            return
        except subprocess.TimeoutExpired:
            pass

    # 插件沙箱可能拒绝给子进程发信号。只等原期限内的自然退出，不清除仍在使用的暂存。
    remaining = deadline - time.monotonic()
    if remaining > 0:
        try:
            process.communicate(timeout=remaining)
            return
        except subprocess.TimeoutExpired:
            pass
    if process.poll() is None:
        raise _CodesignStillRunning(application, action, signal_error)


def _codesign(application, operation, action, *arguments):
    operation.check()
    deadline = time.monotonic() + CODESIGN_TIMEOUT
    process = subprocess.Popen(['/usr/bin/codesign', *arguments, str(application)], stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    with process.stdout, process.stderr:
        try:
            while True:
                operation.check()
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise ValueError('配置器' + action + '超时')
                try:
                    _, stderr = process.communicate(timeout=min(remaining, CODESIGN_POLL_INTERVAL))
                    break
                except subprocess.TimeoutExpired:
                    continue
            operation.check()
        except BaseException:
            _stop_codesign(process, deadline, application, action)
            raise
    if process.returncode != 0:
        raise ValueError('配置器' + action + '失败：' + (stderr.strip() or str(application)))


def _signed_app_tree(application, files):
    expected_files = {*files, SIGNATURE}
    expected_directories = {parent for path in expected_files for parent in path.parents if parent != Path('.')}
    tree = {}
    for path in application.rglob('*'):
        no_symlinks(path)
        relative = path.relative_to(application)
        if path.is_dir() and relative in expected_directories:
            tree[relative.as_posix()] = None
        elif path.is_file() and relative in expected_files:
            digest = file_hash(path)
            if relative in files and relative != EXECUTABLE and digest != hashlib.sha256(files[relative]).hexdigest():
                raise ValueError('配置器文件不匹配，拒绝覆盖：' + str(path))
            tree[relative.as_posix()] = digest
        else:
            raise ValueError('配置器包含额外或无效文件，拒绝覆盖：' + str(path))
    expected_paths = {path.as_posix() for path in expected_files | expected_directories}
    if tree.keys() != expected_paths or not os.access(application / EXECUTABLE, os.X_OK):
        raise ValueError('配置器文件不完整或不可执行，拒绝覆盖：' + str(application))
    return tree


def _verify_existing(generation, application, files, input_hash, operation):
    no_symlinks(generation)
    no_symlinks(application)
    receipt_path = no_symlinks(generation / RECEIPT_NAME)
    finder_metadata = no_symlinks(generation / '.DS_Store')
    expected_entries = {application, receipt_path}
    if finder_metadata.is_file():
        expected_entries.add(finder_metadata)
    if not application.is_dir() or not receipt_path.is_file() or set(generation.iterdir()) != expected_entries:
        raise ValueError('已有配置器代次不完整，拒绝覆盖：' + str(generation))

    receipt = read_json(receipt_path)
    if not isinstance(receipt, dict) or receipt.get('schema') != 1 or receipt.get('inputHash') != input_hash:
        raise ValueError('已有配置器收据与输入不匹配，拒绝覆盖：' + str(generation))
    if receipt != {'schema': 1, 'inputHash': input_hash, 'appTree': _signed_app_tree(application, files)}:
        raise ValueError('已有配置器签后文件与收据不一致，拒绝覆盖：' + str(generation))
    _codesign(application, operation, '验签', '--verify', '--strict')


def _publish_generation(staging, generation):
    # Darwin RENAME_EXCL 保证两个并行准备进程不会替换对方的代次，即使对方目录为空。
    rename = getattr(ctypes.CDLL(None, use_errno=True), 'renamex_np', None)
    if rename is None:
        raise ValueError('当前系统不支持原子发布配置器，请在 macOS 运行')
    rename.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
    rename.restype = ctypes.c_int
    if rename(os.fsencode(staging), os.fsencode(generation), 0x00000004) != 0:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), str(generation))


def prepare_application(package: Path, project: Path, ui_tool: Path, target: Optional[str], operation: Operation,
                        workspace: Optional[Path] = None) -> dict:
    """准备可双击的独立配置器，不写工程配置，也不启动应用。"""
    operation.check()
    package, project, ui_tool = (no_symlinks(path) for path in (package, project, ui_tool))
    tools = no_symlinks(package / 'Tools')
    if not tools.is_dir():
        raise ValueError('缺少配置器工具目录：' + str(tools))
    if project.suffix != '.xcodeproj' or not no_symlinks(project / 'project.pbxproj').is_file():
        raise ValueError('配置器工程路径无效：' + str(project))
    if not ui_tool.is_file() or not os.access(ui_tool, os.X_OK):
        raise ValueError('配置器可执行文件无效：' + str(ui_tool))
    if workspace is not None:
        workspace = no_symlinks(workspace)
        if workspace.suffix != '.xcworkspace' or not workspace.is_dir():
            raise ValueError('配置器工作区路径无效：' + str(workspace))
    if target is not None and (not isinstance(target, str) or not target.strip() or '\x00' in target):
        raise ValueError('配置器 App Target ID 无效')

    metadata = {'schema': 1, 'package': str(package), 'project': str(project), 'target': target,
                'workspace': str(workspace) if workspace is not None else None}
    files = _python_sources(tools)
    files[EXECUTABLE] = ui_tool.read_bytes()
    files[Path('Contents/Resources/WangMaiLaunch.json')] = json_text(metadata).encode()

    info = {'CFBundleExecutable': EXECUTABLE.name, 'CFBundleName': '配置旺脉SDK', 'CFBundlePackageType': 'APPL',
            'CFBundleInfoDictionaryVersion': '6.0', 'CFBundleShortVersionString': '1.0', 'CFBundleVersion': '1'}
    input_hash = fingerprint({'info': info, 'signing': 'adhoc-v1',
                              'files': {path.as_posix(): hashlib.sha256(data).hexdigest() for path, data in files.items()}})
    token = input_hash[:20]
    info['CFBundleIdentifier'] = 'com.bofan.wangmai.configurator.c' + token
    files[Path('Contents/Info.plist')] = plistlib.dumps(info)

    root = no_symlinks(project.parent / 'WangMaiIntegration' / 'Configurators')
    generation = no_symlinks(root / token)
    application = generation / APPLICATION_NAME
    result = {'status': 'launcherReady', 'application': str(application)}
    operation.check()
    if generation.exists():
        _verify_existing(generation, application, files, input_hash, operation)
        return result

    root.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix='.launcher-', dir=root))
    keep_staging = False
    try:
        bundle = staging / APPLICATION_NAME
        for path, data in files.items():
            atomic_write(bundle / path, data)
        (bundle / EXECUTABLE).chmod(0o755)
        _codesign(bundle, operation, '签名', '--force', '--sign', '-', '--timestamp=none')
        _codesign(bundle, operation, '验签', '--verify', '--strict')
        receipt = {'schema': 1, 'inputHash': input_hash, 'appTree': _signed_app_tree(bundle, files)}
        atomic_write(staging / RECEIPT_NAME, json_text(receipt))
        operation.check()
        try:
            _publish_generation(staging, generation)
        except FileExistsError:
            _verify_existing(generation, application, files, input_hash, operation)
    except _CodesignStillRunning as error:
        keep_staging = error.application.parent == staging
        raise
    finally:
        if not keep_staging and staging.exists():
            shutil.rmtree(staging)
    return result
