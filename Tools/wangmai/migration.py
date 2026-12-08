import copy
from pathlib import Path

from .common import atomic_write, json_text, read_json
from .engine import Engine
from .project import Project, canonical_url, render_objects
from .transaction import Operation, audit, commit, project_lock

LEGACY_PRODUCTS = {'XAdFunteeSDKAd': 'funtee', 'XAdQMAd': 'qm', 'XAdSigmobAd': 'sigmob'}


def _package():
    root = Path(__file__).resolve().parent.parent
    return root if (root / 'SPMComponents.json').exists() else root.parent


def detach(project, workspace=None, operation=None, package=None):
    engine = Engine(package or _package(), project, workspace)
    with project_lock(engine.root):
        audit(engine.root)
        state = engine.read_state()
        if not any(target['channels'] for target in state['targets'].values()):
            return {'status': 'NoChange'}
        snapshot = {'schema': 1, 'project': engine.project_path.name, 'targets': state['targets']}
        return engine.apply_many({target: {} for target in state['targets']}, operation=operation, detaching=True, locked=True, upgrade_snapshot=snapshot)


def restore(package, project, workspace=None, operation=None):
    engine = Engine(package, project, workspace)
    with project_lock(engine.root):
        audit(engine.root)
        snapshot = read_json(engine.root / 'upgrade-selection.json')
        state = engine.read_state()
        if not snapshot or snapshot.get('schema') != 1 or snapshot['project'] != engine.project_path.name or not state.get('detachedForUpgrade') or state.get('upgradeTransition') != snapshot.get('transition') or state.get('generation') != snapshot.get('detachedGeneration'):
            raise ValueError('缺少匹配的已解除升级状态与选择快照，不能重复恢复')
        return engine.apply_many({key: value['channels'] for key, value in snapshot['targets'].items()}, operation=operation, locked=True)


def migrate_legacy(package, project, workspace=None, operation=None):
    """先于新版包图运行的迁移入口，只处理旧主包提供的已知产品。"""
    operation = operation or Operation()
    engine = Engine(package, project, workspace)
    operation.check()
    with project_lock(engine.root):
        audit(engine.root)
        engine._ensure_owner()
        if read_json(engine.root / 'selection.json'):
            raise ValueError('已存在新版选择配置，请使用 detach 或 recover')
        source = Project(project, workspace)
        objects = copy.deepcopy(source.objects)
        core_packages = {key for key, item in objects.items() if item.get('isa') == 'XCRemoteSwiftPackageReference' and canonical_url(item.get('repositoryURL', '')) == canonical_url(engine.catalog['core']['url'])}
        legacy = {key: item for key, item in objects.items() if item.get('isa') == 'XCSwiftPackageProductDependency' and item.get('package') in core_packages and item.get('productName') in LEGACY_PRODUCTS}
        if not legacy:
            launcher = engine._kernel()
            operation.check()
            atomic_write(engine.root / 'Tools/wangmai.py', launcher)
            return {'status': 'NoChange', 'message': '没有旧全量适配器产品；图外恢复入口已准备'}
        for key, item in objects.items():
            if item.get('isa') == 'PBXNativeTarget' and key not in source.targets and set(item.get('packageProductDependencies', [])) & legacy.keys():
                raise ValueError('非 App Target 仍使用旧适配器，不能自动迁移')
        snapshot_targets = {}
        removed = set(legacy)
        for target, app in source.targets.items():
            channels = {LEGACY_PRODUCTS[legacy[key]['productName']]: {'mode': 'managed'} for key in app.get('packageProductDependencies', []) if key in legacy}
            has_core = any(objects.get(key, {}).get('package') in core_packages and objects.get(key, {}).get('productName') == 'AdWangMaiSDK' for key in app.get('packageProductDependencies', []))
            if channels or has_core:
                snapshot_targets[target] = {'name': app['name'], 'channels': channels}
            else:
                continue
            objects[target]['packageProductDependencies'] = [key for key in app.get('packageProductDependencies', []) if key not in legacy]
            phase_ids = []
            for key in app.get('buildPhases', []):
                phase = objects[key]
                if phase.get('name') == 'XAdSPM 自动资源':
                    if 'XAD_SPM_RESOURCES' not in phase.get('shellScript', ''):
                        raise ValueError('同名资源阶段不属于旺脉，停止迁移')
                    removed.add(key)
                    continue
                if phase.get('isa') == 'PBXFrameworksBuildPhase':
                    files = []
                    for file in phase.get('files', []):
                        if objects.get(file, {}).get('productRef') in legacy:
                            removed.add(file)
                        else:
                            files.append(file)
                    phase['files'] = files
                phase_ids.append(key)
            objects[target]['buildPhases'] = phase_ids
        for key in removed:
            objects.pop(key, None)
        desired = render_objects(source, objects)
        launcher = engine._kernel()
        snapshot = {'schema': 1, 'project': source.path.name, 'targets': snapshot_targets, 'transition': operation.id, 'detachedGeneration': None}
        state = {'schema': 1, 'project': source.path.name, 'targets': {}, 'objects': {}, 'requiresCleanAfterMigration': True, 'detachedForUpgrade': True, 'upgradeTransition': operation.id}
        result = commit(engine.root, source.file, source.text, desired, state, {'schema': 1, 'status': 'awaitingConfiguration'}, operation=operation, locked=True, extra_after={'upgrade-selection.json': snapshot, 'Tools/wangmai.py': launcher})
        return {'status': 'migrated', 'operation': result['id'], 'message': '旧产品已解除。更新主包后用 restore 或新版菜单恢复渠道，并执行干净构建。'}
