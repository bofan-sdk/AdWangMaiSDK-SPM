"""导出三个 host 发布快照，不修改 Git 或已有发行目录。"""
import argparse
from pathlib import Path
from wangmai.release import export_host_packages, prepare_catalog

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--refresh-catalog', action='store_true')
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    if args.refresh_catalog:
        prepare_catalog(root)
    if args.output:
        for path in export_host_packages(root, args.output):
            print(path)
    if not args.refresh_catalog and not args.output:
        parser.error('请指定 --refresh-catalog 或 --output')
