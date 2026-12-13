# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""恋してしまった星の王子 两分册：按 ROM 发行分支和角色登记提取日文。"""
import argparse
import json
from pathlib import Path
from _lib.hoshioji import extract

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('romfs', type=Path)
    ap.add_argument('output', type=Path)
    ap.add_argument('--audit', type=Path, help='temporary source mapping and coverage summary')
    args = ap.parse_args()
    print(json.dumps(extract(args.romfs, args.output, args.audit), ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
