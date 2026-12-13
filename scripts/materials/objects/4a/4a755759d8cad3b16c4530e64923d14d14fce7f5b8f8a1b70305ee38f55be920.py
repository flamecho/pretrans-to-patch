# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract Dragon Essence - Color My World - from a game folder."""
import argparse
import hashlib
import json
from pathlib import Path
from _lib.dragon_essence import extract

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--summary', type=Path)
    args = parser.parse_args()
    lines, summary = extract(args.source)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text('\n'.join(lines) + '\n', encoding='utf-8-sig', newline='\n')
    summary.update(output_bytes=args.output.stat().st_size, output_sha256=hashlib.sha256(args.output.read_bytes()).hexdigest())
    if args.summary:
        args.summary.parent.mkdir(parents=True, exist_ok=True)
        args.summary.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps({k: v for k, v in summary.items() if k in ('version', 'statistics', 'exclusions', 'coverage', 'output_bytes', 'output_sha256')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
