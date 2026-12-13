# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract Bois 星くずと鉄くずの箱庭 from its preservation RAR or game folder.

Reads original Flash 6 AVM1 tables, keeps both choice branches, associates
inline speakers, and restores the opening and closing chapter cards.
No Flash runtime, JPEXS export, OCR, or media playback is required.
"""
import argparse
import hashlib
import json
from pathlib import Path
from _lib.bois_hosi import parse, render

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source', type=Path)
    ap.add_argument('output', type=Path)
    ap.add_argument('--sevenzip', type=Path, default=Path(__import__('os').environ.get('PRETRANS_PATH_BA9C36FC3B9E', '7z')))
    ap.add_argument('--summary', type=Path)
    args = ap.parse_args()
    tables, chapters, closing, metadata = parse(args.source, args.sevenzip)
    lines, mapping, statistics = render(tables, chapters, closing)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    summary = dict(metadata, statistics=statistics, chapters=chapters, output_sha256=hashlib.sha256(args.output.read_bytes()).hexdigest(), output_bytes=args.output.stat().st_size, mapping=mapping)
    if args.summary:
        args.summary.parent.mkdir(parents=True, exist_ok=True)
        args.summary.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in summary.items() if k not in ('mapping', 'action_counts', 'chapters')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
