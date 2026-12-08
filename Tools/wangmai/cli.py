import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import select
import subprocess
import sys
import tempfile
import time
import uuid

from .common import json_text, read_json
from .engine import Engine
from .launcher import prepare_application
from .project import Project
from .transaction import Operation, audit, recover, project_lock
from .verify import verify


GUI_STARTUP_TIMEOUT = 15.0


class CancellationInput:
    """每次CLI调用独立持有取消管道；不依赖向其他进程发送信号。"""
    def __init__(self, descriptor=0):
        self.descriptor = os.dup(descriptor)

    def cancelled(self):
        # 不消费输入；EOF持续就绪。每次检查同步查询，提交边界不依赖线程调度。
        return self.descriptor is not None and bool(select.select([self.descriptor], [], [], 0)[0])

    def close(self):
        if self.descriptor is not None:
            os.close(self.descriptor)
            self.descriptor = None


def options(engine, target=None):
    project = Project(engine.project_path, engine.workspace)
    state = engine.read_state()
    selected = project.target_id(target) if target else None
    selections = {}
    for key in project.targets:
        choices = state['targets'].get(key, {}).get('channels', {})
        selections[key] = choices
    return {'schema': 1, 'sdkVersion': '8.2.4', 'project': project.path.name, 'projectPath': str(project.path),
            'projectHash': hashlib.sha256(project.text.encode()).hexdigest(), 'target': selected,
            'targets': [{'id': key, 'name': item['name']} for key, item in project.targets.items()],
            'channels': [{'id': c['id'], 'name': c['name'], 'vendorNames': list(c['vendorContracts'])} for c in engine.catalog['channels']],
            'selections': selections, 'unpublished': engine.catalog.get('status') != 'published'}


def stop_gui(process):
    if process.poll() is not None:
        return
    try:
        process.terminate()
    except (PermissionError, ProcessLookupError):
        # Xcode沙箱可能拒绝信号；CLI退出后由配置器的owner监控自行关闭。
        return
    try:
        process.communicate(timeout=2)
    except subprocess.TimeoutExpired:
        try:
            process.kill()
        except (PermissionError, ProcessLookupError):
            return
        process.communicate()


def run_gui(tool, payload, operation):
    operation.check()
    with tempfile.TemporaryDirectory(prefix='wangmai-window-') as directory:
        ready_file = Path(directory).resolve() / 'window.ready'
        token = uuid.uuid4().hex
        arguments = [str(tool), '--selection-ui', '--ready-file', str(ready_file), '--ready-token', token]
        deadline = time.monotonic() + GUI_STARTUP_TIMEOUT
        process = subprocess.Popen(arguments, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        def has_ready_token():
            try:
                return ready_file.read_bytes() == token.encode()
            except FileNotFoundError:
                return False

        first, ready = True, False
        try:
            while True:
                operation.check()
                timeout = 0.2 if ready else min(0.2, max(0, deadline - time.monotonic()))
                try:
                    output, error = process.communicate(json_text(payload) if first else None, timeout=timeout)
                    break
                except subprocess.TimeoutExpired:
                    first = False
                    ready = ready or has_ready_token()
                    if not ready and time.monotonic() >= deadline:
                        raise ValueError('选择窗口未启动，已超过启动等待时间，未应用配置')
            operation.check()
            if process.returncode == 130:
                raise InterruptedError('菜单已取消，未应用配置')
            if process.returncode:
                raise ValueError('选择窗口失败：' + error[-2000:])
            if not ready and not has_ready_token():
                raise ValueError('选择窗口未启动，未应用配置')
            if len(output) > 1024 * 1024:
                raise ValueError('选择窗口返回数据过大')
            value = json.loads(output)
            if value.get('target') not in {x['id'] for x in payload['targets']} or not isinstance(value.get('choices'), dict):
                raise ValueError('选择窗口返回格式不合法')
            return value
        finally:
            stop_gui(process)


def default_package():
    kernel = Path(__file__).resolve().parent.parent
    return kernel if (kernel / 'SPMComponents.json').exists() else kernel.parent


def parser():
    top = argparse.ArgumentParser(description='旺脉渠道选择、包依赖配置、原生锁验证与图外恢复')
    commands = top.add_subparsers(dest='command', required=True)
    for command in ['configure', 'status', 'verify', 'recover', 'detach', 'restore', 'migrate']:
        sub = commands.add_parser(command)
        sub.add_argument('--project', required=True, type=Path)
        sub.add_argument('--workspace', type=Path)
        sub.add_argument('--package', type=Path, default=default_package())
        sub.add_argument('--json', action='store_true')
        if command == 'configure':
            sub.add_argument('--target')
            sub.add_argument('--channels', nargs='*', help='如 funtee:managed sigmob:host；空列表表示主包')
            sub.add_argument('--host-sdk', action='append', default=[], help='如 sigmob=/path/to/vendor')
            sub.add_argument('--gui', action='store_true')
            sub.add_argument('--prepare-app', action='store_true')
            sub.add_argument('--ui-tool', type=Path)
            sub.add_argument('--parent-pid', type=int)
            sub.add_argument('--cancel-on-stdin-close', action='store_true')
        if command == 'verify':
            sub.add_argument('--checkouts', type=Path)
        if command == 'recover':
            sub.add_argument('--operation', required=True)
            sub.add_argument('--action', choices=['finish', 'rollback'], required=True)
    return top


def main(argv=None):
    args = parser().parse_args(argv)
    operation = Operation()
    operation.parent_pid = getattr(args, 'parent_pid', None)
    previous_signals = {}
    for event in [signal.SIGTERM, signal.SIGINT]:
        previous_signals[event] = signal.signal(event, lambda number, frame: setattr(operation, 'cancelled', True))
    cancellation_input = None
    try:
        if getattr(args, 'cancel_on_stdin_close', False):
            cancellation_input = CancellationInput()
            operation.cancellation_check = cancellation_input.cancelled
        operation.check()
        root = args.project.resolve().parent / 'WangMaiIntegration'
        if args.command == 'recover':
            result = recover(root, args.operation, args.action)
            result = {'status': result['status'], 'operation': result['id']}
        elif args.command == 'status':
            audit(root)
            state = read_json(root / 'selection.json', {})
            result = {k: v for k, v in state.items() if k in ['project', 'targets', 'generation', 'catalogHash']}
            result['lock'] = read_json(root / 'adapters.lock.json', {})
        elif args.command == 'verify':
            result = verify(args.package, args.project, args.checkouts, args.workspace)
        elif args.command == 'detach':
            from .migration import detach
            result = detach(args.project, args.workspace, operation, args.package)
        elif args.command == 'restore':
            from .migration import restore
            result = restore(args.package, args.project, args.workspace, operation)
        elif args.command == 'migrate':
            from .migration import migrate_legacy
            result = migrate_legacy(args.package, args.project, args.workspace, operation)
        else:
            engine = Engine(args.package, args.project, args.workspace)
            if args.prepare_app:
                if args.gui or args.channels is not None or not args.ui_tool:
                    raise ValueError('准备配置器需要 --ui-tool，不能同时指定 --gui 或 --channels')
                payload = options(engine, args.target)
                with project_lock(engine.root):
                    audit(engine.root)
                    operation.check()
                    engine._ensure_owner()
                    result = prepare_application(engine.package, engine.project_path, args.ui_tool,
                                                 payload['target'], operation, args.workspace)
            elif args.gui:
                if not args.ui_tool:
                    raise ValueError('缺少图形选择器，请从 Xcode 运行菜单，或使用 --channels')
                audit(engine.root)
                payload = options(engine, args.target)
                selected = run_gui(args.ui_tool, payload, operation)
                result = engine.apply(selected['target'], selected['choices'], operation, payload['projectHash'])
            else:
                if args.channels is None or not args.target:
                    raise ValueError('CLI 请指定 --target 和 --channels；仅主包使用空 --channels')
                providers = {}
                for value in args.host_sdk:
                    key, separator, path = value.partition('=')
                    if not separator or not path:
                        raise ValueError('--host-sdk 格式为 渠道=目录')
                    providers[key] = path
                choices = {}
                for item in args.channels:
                    key, separator, mode = item.partition(':')
                    mode = mode if separator else 'managed'
                    if key in choices:
                        raise ValueError('渠道重复：' + key)
                    choices[key] = {'mode': mode}
                    if mode == 'host':
                        choices[key]['providerRoot'] = providers.get(key, '')
                result = engine.apply(args.target, choices, operation)
        if args.json:
            print(json_text(result), end='')
        elif result.get('status') == 'launcherReady':
            print('配置器已准备，请双击：' + result['application'])
            print('此命令已结束；在配置器内勾选渠道并应用后，Xcode 才会解析所选依赖。')
        elif result.get('status') == 'NoChange':
            print('配置未变化。')
        elif result.get('status') == 'applied':
            print('配置已应用。请等待 Xcode 解析并拉取所选仓库，必要时执行 Resolve Package Versions。')
            if result.get('requiresClean'):
                print('资源供应发生交接：首次构建请执行 Product > Clean Build Folder 或使用新构建输出。')
            print('解析后运行 verify 确认版本和制品；配置完成不代表下载或构建已成功。')
        else:
            print(json_text(result), end='')
        return 0
    except (InterruptedError, KeyboardInterrupt):
        print('配置已取消；提交前的取消不会修改工程。', file=sys.stderr)
        return 130
    except (ValueError, OSError, KeyError, TypeError, json.JSONDecodeError) as error:
        print('配置失败：' + str(error), file=sys.stderr)
        return 1
    finally:
        operation.cancellation_check = None
        if cancellation_input:
            cancellation_input.close()
        for event, handler in previous_signals.items():
            signal.signal(event, handler)
