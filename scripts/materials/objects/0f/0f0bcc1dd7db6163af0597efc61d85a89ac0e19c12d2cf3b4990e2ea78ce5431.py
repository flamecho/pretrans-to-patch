# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Ukkarikon (Switch): typed Naninovel CMsg, choices, and Japanese story summaries."""
from pathlib import Path
import argparse
import hashlib
import json
from _lib.ukkari import extract

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Game directory or its RomFS directory')
    parser.add_argument('output', type=Path)
    parser.add_argument('--hero', default='主人公', help='Authorized protagonist placeholder')
    parser.add_argument('--audit', type=Path, help='Optional temporary provenance directory')
    args = parser.parse_args()
    rows, summary = extract(args.source, args.hero)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('w', encoding='utf-8-sig', newline='\n') as output:
        for row in rows:
            output.write(row['text'] + '\n')
    raw = args.output.read_bytes()
    summary.update(output_bytes=len(raw), output_sha256=hashlib.sha256(raw).hexdigest(), hero=args.hero)
    if args.audit:
        args.audit.mkdir(parents=True, exist_ok=True)
        (args.audit / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        with (args.audit / 'rows.jsonl').open('w', encoding='utf-8', newline='\n') as audit:
            for row in rows:
                audit.write(json.dumps(row, ensure_ascii=False) + '\n')
    print(json.dumps({k: summary[k] for k in ('japanese_scripts', 'choices', 'narrative_summaries', 'rows', 'output_bytes', 'output_sha256')}, ensure_ascii=False))
if __name__ == '__main__':
    main()
