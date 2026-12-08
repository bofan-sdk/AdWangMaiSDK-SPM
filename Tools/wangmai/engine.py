import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import re
from contextlib import contextmanager, nullcontext

from .catalog import load_catalog, validate_host
from .common import atomic_write, file_hash, fingerprint, generation_files, json_text, no_symlinks, read_json
from .project import Project, WRAPPERS, canonical_url, patch_project
from .resources import file_lists, render_script
from .transaction import Operation, audit, commit, project_lock


def package_manifest(catalog, union):
    channels = {c['id']: c for c in catalog['channels']}
    products, dependencies, targets = [], [], []
    for key in sorted(union):
        channel, mode = channels[key], union[key]['mode']
        variant = channel[mode]
        wrapper = WRAPPERS[key]
        repository = channel['url'].rsplit('/', 1)[-1].removesuffix('.git')
        products.append('.library(name: "' + wrapper + '", targets: ["' + wrapper + '"])')
        dependencies.append('.package(url: "' + channel['url'] + '", exact: "' + variant['version'] + '")')
        targets.append('.target(name: "' + wrapper + '", dependencies: [.product(name: "' + variant['product'] + '", package: "' + repository + '")])')
    return ('// swift-tools-version:5.7\nimport PackageDescription\n\nlet package = Package(\n'
            '    name: "WangMaiAdapters", platforms: [.iOS("11.0")],\n'
            '    products: [\n        ' + ',\n        '.join(products) + '\n    ],\n'
            '    dependencies: [\n        ' + ',\n        '.join(dependencies) + '\n    ],\n'
            '    targets: [\n        ' + ',\n        '.join(targets) + '\n    ]\n)\n')


class Engine:
    def __init__(self, package, project, workspace=None):
        self.package = Path(package)
        self.catalog = load_catalog(self.package)
        self.catalog_hash = fingerprint(self.catalog)
        self.project_path = no_symlinks(project)
        self.workspace = workspace
        self.root = self.project_path.parent / 'WangMaiIntegration'
        self._created_paths = {}

    def read_state(self):
        state = read_json(self.root / 'selection.json', {'schema': 1, 'project': self.project_path.name, 'targets': {}, 'objects': {}})
        if state.get('schema') != 1 or state.get('project') != self.project_path.name:
            raise ValueError('此管理目录属于其他工程或格式不支持')
        return state

    def _ensure_owner(self):
        expected = {'schema': 1, 'project': self.project_path.name}
        marker = self.root / '.owner.json'
        previous = read_json(marker)
        if previous is not None:
            if previous != expected:
                raise ValueError('管理目录归属不同工程，拒绝覆盖')
            return
        def empty_control_tree(path):
            return path.name in ['Generations', 'Tools', '.staging', '.transactions'] and path.is_dir() and not path.is_symlink() and not any(p.is_file() or p.is_symlink() for p in path.rglob('*'))
        existing = [p for p in self.root.iterdir() if p.name not in ['.locks', '.DS_Store'] and not empty_control_tree(p)] if self.root.exists() else []
        if existing:
            raise ValueError('已有 WangMaiIntegration 内容但无法确认所有权，请先备份并人工确认')
        atomic_write(marker, json_text(expected))
        self._record_created(marker)

    def _record_created(self, path, inode=None):
        self._created_paths[path] = inode if inode is not None else path.stat().st_ino

    def _validate_core(self, project, target):
        linked = project.linked_products(target)
        matches = [item for item in linked if item.get('productName') == 'AdWangMaiSDK']
        if len(matches) != 1:
            raise ValueError('请先将 AdWangMaiSDK 主产品实际链接到当前 App Target')
        item = project.objects.get(matches[0].get('package'), {})
        if item.get('isa') != 'XCRemoteSwiftPackageReference' or canonical_url(item.get('repositoryURL', '')) != canonical_url(self.catalog['core']['url']):
            raise ValueError('主产品必须来自指定主包仓库')
        if item.get('requirement') != {'kind': 'exactVersion', 'version': '8.2.4'}:
            raise ValueError('当前主包必须使用精确版本 8.2.4，请先在 Xcode 修改版本要求')

    def _normalize(self, project, target, choices):
        if not isinstance(choices, dict):
            raise ValueError('渠道选择必须为对象')
        channels = {c['id']: c for c in self.catalog['channels']}
        result = {}
        for key, choice in sorted(choices.items()):
            if key not in channels or not isinstance(choice, dict) or choice.get('mode') not in ['managed', 'host']:
                raise ValueError('渠道或供应方式无效：' + str(key))
            channel = channels[key]
            value = {'mode': choice['mode']}
            if choice['mode'] == 'managed':
                present = project.existing_vendors(channel)
                if present:
                    raise ValueError(channel['name'] + ' 已有厂商 SDK／资源供应，不能重复接入：' + ', '.join(x['name'] for x in present))
            else:
                raw = choice.get('providerRoot', '')
                if not raw:
                    raise ValueError(channel['name'] + ' 请选择宿主 SDK 所在目录')
                provider = Path(raw)
                if choice.get('providerCheckout') and self.package.parent.name == 'checkouts':
                    provider = self.package.parent / choice['providerCheckout']
                if not provider.is_absolute():
                    provider = project.path.parent / provider
                provider = no_symlinks(provider)
                project.existing_vendors(channel, provider)
                proof = project.provider_evidence(channel, provider, target)
                evidence = validate_host(channel, provider, proof)
                value['providerRoot'] = os.path.relpath(provider, project.path.parent) if provider.is_relative_to(project.path.parent) else str(provider)
                if 'checkouts' in provider.parts:
                    index = provider.parts.index('checkouts')
                    value['providerCheckout'] = '/'.join(provider.parts[index + 1:])
                value['evidence'] = evidence
            result[key] = value
        return result

    def _union(self, targets):
        result = {}
        for target in targets.values():
            for key, choice in target['channels'].items():
                if key in result and result[key]['mode'] != choice['mode']:
                    raise ValueError('同工程不能混用同一渠道的 host／managed 供应：' + key)
                if key in result and choice['mode'] == 'host' and fingerprint({n: c['slices'] for n, c in result[key]['evidence']['components'].items()}) != fingerprint({n: c['slices'] for n, c in choice['evidence']['components'].items()}):
                    raise ValueError('同工程同厂商的宿主版本指纹不一致：' + key)
                result[key] = choice
        return result

    def _kernel(self):
        self._ensure_owner()
        source = Path(__file__).resolve().parent.parent
        files = {}
        for p in sorted(source.rglob('*.py')):
            if '__pycache__' not in p.parts:
                files[p.relative_to(source).as_posix()] = p.read_bytes()
        token = fingerprint({'files': {k: hashlib.sha256(v).hexdigest() for k, v in files.items()}, 'catalog': self.catalog_hash})[:20]
        destination = self.root / 'Tools/Versions' / token
        files['SPMComponents.json'] = json_text(self.catalog).encode()
        if destination.exists():
            if any(not (destination / name).is_file() or (destination / name).read_bytes() != contents for name, contents in files.items()):
                raise ValueError('不可变恢复内核不完整或被修改，拒绝覆盖')
        else:
            destination.parent.mkdir(parents=True, exist_ok=True)
            staged = Path(tempfile.mkdtemp(prefix='.kernel-', dir=destination.parent))
            self._record_created(staged)
            try:
                for name, contents in files.items():
                    atomic_write(staged / name, contents)
                inode = staged.stat().st_ino
                os.rename(staged, destination)
                self._record_created(destination, inode)
            finally:
                if staged.exists():
                    shutil.rmtree(staged)
        launcher = ('#!/usr/bin/env python3\nfrom pathlib import Path\nimport sys\n'
                    'sys.path.insert(0, str(Path(__file__).resolve().parent / "Versions" / "' + token + '"))\n'
                    'from wangmai.cli import main\nraise SystemExit(main())\n')
        return launcher

    @contextmanager
    def _cancel_scope(self, operation):
        self._created_paths = {}
        try:
            yield
        except InterruptedError:
            journal_path = self.root / '.transactions' / operation.id / 'journal.json'
            journal = read_json(journal_path)
            if journal and journal.get('status') != 'rolledBack':
                raise
            for path, inode in sorted(self._created_paths.items(), key=lambda item: len(item[0].parts), reverse=True):
                if path.exists() and not path.is_symlink() and path.stat().st_ino == inode:
                    shutil.rmtree(path) if path.is_dir() else path.unlink()
            if journal and journal.get('id') == operation.id and Path(journal['original']).stat().st_ino == journal.get('candidateInode'):
                shutil.rmtree(journal_path.parent)
            raise

    def _generation_files(self, state, previous, generation):
        union = self._union(state['targets'])
        files = {'Catalog.json': json_text(self.catalog)}
        if union:
            files['WangMaiAdapters/Package.swift'] = package_manifest(self.catalog, union)
            for key in sorted(union):
                wrapper = WRAPPERS[key]
                files['WangMaiAdapters/Sources/' + wrapper + '/Integration.swift'] = 'public enum ' + wrapper + ' {}\n'
        channels = {c['id']: c for c in self.catalog['channels']}
        phases = {}
        for target, selection in state['targets'].items():
            resources = list(self.catalog['coreResources'])
            for key, choice in selection['channels'].items():
                if choice['mode'] == 'managed':
                    resources.extend(channels[key]['managed'].get('resources', []))
            names = {}
            for resource in resources:
                if resource['name'] in names and names[resource['name']] != resource['entries']:
                    raise ValueError('同名资源内容不一致：' + resource['name'])
                names[resource['name']] = resource['entries']
            old_choices = previous.get('targets', {}).get(target, {}).get('channels', {})
            removed_or_changed = any(key not in selection['channels'] or selection['channels'][key]['mode'] != old['mode'] for key, old in old_choices.items())
            # 旧阶段可能管理过厂商资源；首次切到新引擎统一要求干净输出。
            legacy = previous.get('requiresCleanAfterMigration', False)
            project = self._active_project
            for phase_id in project.targets[target].get('buildPhases', []):
                phase = project.objects.get(phase_id, {})
                if phase.get('name') == 'XAdSPM 自动资源' and phase_id not in previous.get('objects', {}):
                    legacy = True
            signature = fingerprint({'resources': resources, 'supply': {k: v['mode'] for k, v in selection['channels'].items()}})
            prior_generation = previous.get('generation')
            prior_spec = read_json(self.project_path.parent / prior_generation / ('Resources/' + target + '-spec.json'), {}) if prior_generation else {}
            forbidden = set(prior_spec.get('cleanSignatures', []))
            if removed_or_changed and prior_spec:
                forbidden.add(prior_spec['signature'])
            clean_any = legacy or prior_spec.get('cleanAny', False) or (prior_spec.get('requiresClean', False) and 'cleanSignatures' not in prior_spec)
            spec = {'resources': resources, 'signature': signature, 'requiresClean': bool(forbidden) or clean_any,
                    'cleanSignatures': sorted(forbidden), 'cleanAny': clean_any, 'enforceOwnershipHandover': True}
            # 同一代次重用既有冷构建门禁，避免重复配置把它悄悄清除。
            old_spec_path = self.project_path.parent / generation / 'Resources' / (target + '-spec.json')
            if old_spec_path.exists():
                old_spec = read_json(old_spec_path)
                if old_spec['signature'] == signature:
                    spec['requiresClean'] = old_spec['requiresClean']
            inputs, outputs = file_lists(spec)
            stem = 'Resources/' + target
            files[stem + '-spec.json'] = json_text(spec)
            files[stem + '-inputs.xcfilelist'] = ''.join(x + '\n' for x in inputs)
            files[stem + '-outputs.xcfilelist'] = ''.join(x + '\n' for x in outputs)
            files[stem + '-script.sh'] = render_script(spec)
            phases[target] = {'script': files[stem + '-script.sh'],
                              'inputs': '$(SRCROOT)/' + generation + '/' + stem + '-inputs.xcfilelist',
                              'outputs': '$(SRCROOT)/' + generation + '/' + stem + '-outputs.xcfilelist'}
        return files, phases, union

    def apply(self, target, choices, operation=None, expected_project_hash=None, hook=None):
        return self.apply_many({target: choices}, operation, expected_project_hash, hook)

    def apply_many(self, selections, operation=None, expected_project_hash=None, hook=None, detaching=False, locked=False, upgrade_snapshot=None):
        operation = operation or Operation()
        operation.check()
        with (nullcontext() if locked else project_lock(self.root)), self._cancel_scope(operation):
            audit(self.root)
            self._ensure_owner()
            project = Project(self.project_path, self.workspace)
            project.checkouts = self.package.parent if self.package.parent.name == 'checkouts' else None
            self._active_project = project
            if expected_project_hash and hashlib.sha256(project.text.encode()).hexdigest() != expected_project_hash:
                raise ValueError('选择窗口打开后工程发生变化，请重新运行菜单')
            previous = self.read_state()
            state = copy.deepcopy(previous)
            changed = set()
            if detaching and (any(selections.values()) or set(selections) != set(previous['targets'])):
                raise ValueError('detach 只能一次解除全部受管渠道')
            for raw_target, choices in selections.items():
                target = project.target_id(raw_target)
                if not detaching:
                    self._validate_core(project, target)
                changed.add(target)
                state['targets'][target] = {'name': project.targets[target]['name'], 'channels': self._normalize(project, target, choices)}
            for key, selection in state['targets'].items():
                if key not in project.targets:
                    raise ValueError('已配置 App Target 不再存在：' + key)
                selection['name'] = project.targets[key]['name']
                # 所有 host 供应每次重新核验，不能复用过期的路径和内容证据。
                if key not in changed:
                    selection['channels'] = self._normalize(project, key, selection['channels'])
            self._union(state['targets'])
            same_choices = previous.get('catalogHash') == self.catalog_hash and previous['targets'] == state['targets']
            token = fingerprint({'catalog': self.catalog_hash, 'targets': state['targets'], 'previous': previous.get('generation')})[:20]
            generation = previous['generation'] if same_choices else 'WangMaiIntegration/Generations/' + token
            files, phases, union = self._generation_files(state, previous, generation)
            package_path = generation + '/WangMaiAdapters' if union else None
            text, owned = patch_project(project, state, package_path, phases)
            state.update(schema=1, catalogHash=self.catalog_hash, generation=generation, objects=owned,
                         workspace=os.path.relpath(project.workspace, project.path.parent) if project.workspace else None,
                         generationFiles={name: hashlib.sha256(value.encode()).hexdigest() for name, value in files.items()})
            state.pop('requiresCleanAfterMigration', None)
            if detaching:
                state['detachedForUpgrade'] = True
                state['upgradeTransition'] = operation.id
            else:
                state.pop('detachedForUpgrade', None)
                state.pop('upgradeTransition', None)
            destination = self.project_path.parent / generation
            if destination.exists():
                if generation_files(destination) != state['generationFiles']:
                    raise ValueError('不可变 generation 文件集合被修改，停止覆盖')
                for name, value in files.items():
                    path = no_symlinks(destination / name)
                    if not path.is_file() or path.read_text() != value:
                        raise ValueError('不可变 generation 被修改，停止覆盖：' + str(path))
            operation.check()
            if text == project.text and state == previous:
                return {'status': 'NoChange', 'generation': generation}
            created = not destination.exists()
            staging = no_symlinks(self.root / '.staging' / operation.id)
            try:
                if created:
                    staging.mkdir(parents=True, exist_ok=False)
                    self._record_created(staging)
                    for name, value in files.items():
                        operation.check()
                        atomic_write(staging / name, value)
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    inode = staging.stat().st_ino
                    os.rename(staging, destination)
                    self._record_created(destination, inode)
                launcher = self._kernel()
                operation.check()
            except InterruptedError:
                raise
            lock = {'schema': 1, 'status': 'awaitingResolution', 'catalogHash': self.catalog_hash,
                    'generation': generation, 'core': {'url': self.catalog['core']['url'], 'version': '8.2.4'},
                    'channels': {key: {'mode': choice['mode'], 'url': next(c['url'] for c in self.catalog['channels'] if c['id'] == key),
                                      'version': '8.2.4' if choice['mode'] == 'managed' else '8.2.4-host.1'} for key, choice in union.items()}}
            old_lock = read_json(self.root / 'adapters.lock.json', {})
            history = copy.deepcopy(old_lock.get('revisionHistory', {}))
            for constraint in [old_lock.get('core', {}), *old_lock.get('channels', {}).values()]:
                if constraint.get('url'):
                    url = canonical_url(constraint['url'])
                    if url in old_lock.get('revisions', {}):
                        history.setdefault(url, {})[constraint['version']] = old_lock['revisions'][url]
            lock['revisionHistory'] = history
            lock['revisions'] = {canonical_url(c['url']): history[canonical_url(c['url'])][c['version']]
                                 for c in [lock['core'], *lock['channels'].values()]
                                 if c['version'] in history.get(canonical_url(c['url']), {})}
            extra = {'Tools/wangmai.py': launcher}
            if upgrade_snapshot is not None:
                upgrade_snapshot.update(transition=operation.id, detachedGeneration=generation)
                extra['upgrade-selection.json'] = upgrade_snapshot
            try:
                result = commit(self.root, project.file, project.text, text, state, lock, hook, operation, locked=True, extra_after=extra)
            except InterruptedError:
                raise
            return {'status': 'applied', 'generation': generation, 'operation': result['id'], 'awaitingResolution': True,
                    'requiresClean': any(read_json(destination / ('Resources/' + key + '-spec.json'))['requiresClean'] for key in state['targets'])}
