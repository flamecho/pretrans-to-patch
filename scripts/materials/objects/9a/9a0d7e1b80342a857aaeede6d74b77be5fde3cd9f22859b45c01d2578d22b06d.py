# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract registered English Astoria dialogue, choices and chapter summaries."""
import argparse, hashlib, json
from pathlib import Path
from _lib.astoria import load, assemble, source_hashes

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source', type=Path, help='Exported astoriafateskiss folder')
    ap.add_argument('output', type=Path)
    ap.add_argument('--hero', required=True, help='Replacement for both protagonist name slots; full-name pairs collapse once')
    ap.add_argument('--cache', type=Path, help='Optional task-local parsed JSON cache')
    ap.add_argument('--audit', type=Path, help='Optional task-local source mappings and summary')
    a = ap.parse_args()
    if a.cache and a.cache.exists():
        cache = json.loads(a.cache.read_text(encoding='utf-8'))
        if cache.get('profile') != 1 or cache['verified_sources'] != source_hashes(a.source):
            raise ValueError('Parsed cache source changed')
    else:
        cache = load(a.source)
        if a.cache:
            a.cache.write_text(json.dumps(cache, ensure_ascii=False, separators=(',', ':')), encoding='utf-8', newline='\n')
    rows, summary = assemble(cache, a.hero)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    with a.output.open('w', encoding='utf-8-sig', newline='\n') as f:
        for row in rows:
            f.write(row['text'] + '\n')
    raw = a.output.read_bytes()
    summary.update(output_bytes=len(raw), output_sha256=hashlib.sha256(raw).hexdigest())
    if a.audit:
        a.audit.mkdir(parents=True, exist_ok=True)
        (a.audit / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=1) + '\n', encoding='utf-8', newline='\n')
        with (a.audit / 'rows.jsonl').open('w', encoding='utf-8', newline='\n') as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + '\n')
    print(json.dumps({k: summary[k] for k in ('registered_scripts', 'messages', 'choices', 'narrative_summaries', 'ui_prompts', 'rows', 'output_bytes', 'output_sha256')}, ensure_ascii=False))
if __name__ == '__main__':
    main()
