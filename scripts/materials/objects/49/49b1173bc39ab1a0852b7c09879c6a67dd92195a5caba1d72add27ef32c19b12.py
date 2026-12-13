# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""マスカレード・キス～危険な駆け引き～: typed Japanese text and narrative summaries."""
import argparse
import hashlib
import json
from pathlib import Path
from _lib.maskiss import assemble, load

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('romfs', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--hero', required=True, help='User-approved protagonist placeholder')
    parser.add_argument('--audit', type=Path)
    args = parser.parse_args()
    rows, summary = assemble(load(args.romfs), args.hero)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join((row['text'] for row in rows)) + '\n')
    raw = args.out.read_bytes()
    summary.update(output_bytes=len(raw), output_sha256=hashlib.sha256(raw).hexdigest(), hero=args.hero)
    if args.audit:
        args.audit.mkdir(parents=True, exist_ok=True)
        (args.audit / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
        with (args.audit / 'rows.jsonl').open('w', encoding='utf-8', newline='\n') as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + '\n')
    print(json.dumps({k: summary[k] for k in ('japanese_scripts', 'rows', 'counts', 'routes', 'narrative_summaries', 'output_bytes', 'output_sha256')}, ensure_ascii=False))
if __name__ == '__main__':
    main()
