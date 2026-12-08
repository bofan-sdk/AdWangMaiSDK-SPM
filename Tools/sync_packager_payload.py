"""将选配工具作为打包器发行模板同步；不包含SDK二进制，不修改Git。"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil


def sync(core, packager):
    core, packager = Path(core), Path(packager)
    destination = packager / 'packager/spm_payload'
    source_files = [core / 'Package@swift-5.7.swift', core / 'README.md']
    for folder, suffix in [('Tools', '.py'), ('Plugins', '.swift'), ('Sources/WangMaiConfigurator', '.swift')]:
        source_files.extend(p for p in (core / folder).rglob('*' + suffix) if '__pycache__' not in p.parts)
    files = {}
    for source in sorted(source_files):
        relative = source.relative_to(core)
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        files[relative.as_posix()] = hashlib.sha256(source.read_bytes()).hexdigest()
    (destination / 'payload-manifest.json').write_text(json.dumps({'schema': 1, 'files': files}, ensure_ascii=False, sort_keys=True, indent=2) + '\n')
    return destination


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--packager-root', required=True, type=Path)
    args = parser.parse_args()
    print(sync(Path(__file__).resolve().parent.parent, args.packager_root))
