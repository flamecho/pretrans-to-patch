# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Romance MD (Switch 1.0.2): Japanese dialogue, choices and chapter summaries."""
import argparse, hashlib, json
from pathlib import Path
from _lib.stc import load, assemble

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Extracted game directory or RomFS')
    parser.add_argument('output', type=Path)
    parser.add_argument('--hero', default='主人公', help='Authorized protagonist placeholder')
    parser.add_argument('--audit', type=Path, help='Optional temporary provenance directory')
    args = parser.parse_args()
    rows, summary = assemble(load(args.source), args.hero)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('w', encoding='utf-8-sig', newline='\n') as output:
        for row in rows:
            output.write(row['text'] + '\n')
    summary.update(output_bytes=args.output.stat().st_size, output_sha256=hashlib.sha256(args.output.read_bytes()).hexdigest(), hero=args.hero)
    if args.audit:
        args.audit.mkdir(parents=True, exist_ok=True)
        (args.audit / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        with (args.audit / 'rows.jsonl').open('w', encoding='utf-8', newline='\n') as out:
            for row in rows:
                out.write(json.dumps(row, ensure_ascii=False) + '\n')
    print(json.dumps({k: summary[k] for k in ('japanese_scripts', 'english_scripts', 'rows', 'narrative_summaries', 'choice_groups', 'output_bytes', 'output_sha256')}, ensure_ascii=False))
if __name__ == '__main__':
    main()
