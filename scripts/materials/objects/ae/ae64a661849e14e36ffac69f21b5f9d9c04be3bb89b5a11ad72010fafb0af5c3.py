# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""特別捜査★密着24時 (Switch): Japanese scripts, choices and story summaries."""
import argparse
import hashlib
import json
from pathlib import Path
from _lib.tokuso import extract

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--hero', default='主人公', help='Authorized protagonist placeholder')
    parser.add_argument('--audit', type=Path, help='Optional temporary source mappings')
    args = parser.parse_args()
    rows, summary = extract(args.source, args.hero)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('w', encoding='utf-8-sig', newline='\n') as out:
        for row in rows:
            out.write(row['text'] + '\n')
    raw = args.output.read_bytes()
    summary.update(output_bytes=len(raw), output_sha256=hashlib.sha256(raw).hexdigest(), hero=args.hero)
    if args.audit:
        args.audit.mkdir(parents=True, exist_ok=True)
        (args.audit / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
        with (args.audit / 'rows.jsonl').open('w', encoding='utf-8', newline='\n') as out:
            for row in rows:
                out.write(json.dumps(row, ensure_ascii=False) + '\n')
    print(json.dumps({k: summary[k] for k in ('japanese_scripts', 'english_scripts', 'choices', 'narrative_summaries', 'rows', 'output_bytes', 'output_sha256')}, ensure_ascii=False))
if __name__ == '__main__':
    main()
