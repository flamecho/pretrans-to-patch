# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract Anicon - Animal Complex - Rabbit's Path from its archive or folder."""
import argparse
import hashlib
import json
from pathlib import Path
from _lib.anicon_rabbit import extract

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source', type=Path)
    ap.add_argument('output', type=Path)
    ap.add_argument('--sevenzip', type=Path, default=Path(__import__('os').environ.get('PRETRANS_PATH_BA9C36FC3B9E', '7z')))
    ap.add_argument('--summary', type=Path)
    args = ap.parse_args()
    lines, summary = extract(args.source, args.sevenzip)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text('\n'.join(lines) + '\n', encoding='utf-8-sig', newline='\n')
    summary.update(output_bytes=args.output.stat().st_size, output_sha256=hashlib.sha256(args.output.read_bytes()).hexdigest())
    if args.summary:
        args.summary.parent.mkdir(parents=True, exist_ok=True)
        args.summary.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps({k: v for k, v in summary.items() if k not in ('mapping', 'chapters')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
