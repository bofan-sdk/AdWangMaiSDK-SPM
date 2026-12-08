import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys

from .common import json_text, read_json
from .engine import Engine
from .project import Project
from .transaction import Operation, audit, recover
from .verify import verify


def options(engine, target=None):
    project = Project(engine.project_path, engine.workspace)
    state = engine.read_state()
    selected = project.target_id(target) if target else None
    selections = {}
    for key in project.targets:
        choices = state['targets'].get(key, {}).get('channels', {})
        selections[key] = choices
    return {'schema': 1, 'sdkVersion': '8.2.4', 'project': project.path.name,
            'projectHash': hashlib.sha256(project.text.encode()).hexdigest(), 'target': selected,
            'targets': [{'id': key, 'name': item['name']} for key, item in project.targets.items()],
            'channels': [{'id': c['id'], 'name': c['name'], 'vendorNames': list(c['vendorContracts'])} for c in engine.catalog['channels']],
            'selections': selections, 'unpublished': engine.catalog.get('status') != 'published'}


def run_gui(tool, payload, operation):
    operation.check()
    process = subprocess.Popen([str(tool)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    first = True
    try:
        while True:
            if operation.parent_pid is not None and os.getppid() != operation.parent_pid:
                operation.cancelled = True
            if operation.cancelled:
                process.terminate()
                try:
                    process.communicate(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.communicate()
                raise InterruptedError('菜单已取消，未应用配置')
            try:
                output, error = process.communicate(json_text(payload) if first else None, timeout=0.2)
                break
            except subprocess.TimeoutExpired:
                first = False
        if process.returncode == 130:
            raise InterruptedError('菜单已取消，未应用配置')
        if process.returncode:
            raise ValueError('选择窗口失败：' + error[-2000:])
        if len(output) > 1024 * 1024:
            raise ValueError('选择窗口返回数据过大')
        value = json.loads(output)
        if value.get('target') not in {x['id'] for x in payload['targets']} or not isinstance(value.get('choices'), dict):
            raise ValueError('选择窗口返回格式不合法')
        return value
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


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
            sub.add_argument('--ui-tool', type=Path)
            sub.add_argument('--parent-pid', type=int)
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
    try:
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
            if args.gui:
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
        for event, handler in previous_signals.items():
            signal.signal(event, handler)
