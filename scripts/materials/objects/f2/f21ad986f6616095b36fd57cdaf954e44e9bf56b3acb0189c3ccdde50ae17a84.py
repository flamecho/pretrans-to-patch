# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract Love & Legends English dialogue, choices and displayed season summaries."""
import argparse, hashlib, json
from pathlib import Path
from _lib.love_legends import load, assemble

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--name-policy', choices=['templates', 'hero'], required=True)
    p.add_argument('--hero', default='主人公')
    p.add_argument('--cache', type=Path, help='Optional temporary parser cache')
    p.add_argument('--audit', type=Path)
    a = p.parse_args()
    if a.cache and a.cache.exists():
        cache = json.loads(a.cache.read_text(encoding='utf8'))
    else:
        cache = load(a.source)
        if a.cache:
            a.cache.write_text(json.dumps(cache, ensure_ascii=False, separators=(',', ':')), encoding='utf8')
    rows, summary = assemble(cache, a.name_policy, a.hero)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    with a.output.open('w', encoding='utf-8-sig', newline='\n') as f:
        for r in rows:
            f.write(r['text'] + '\n')
    raw = a.output.read_bytes()
    summary.update(output_bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    if a.audit:
        a.audit.mkdir(parents=True, exist_ok=True)
        (a.audit / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=1) + '\n', encoding='utf8')
        with (a.audit / 'rows.jsonl').open('w', encoding='utf8', newline='\n') as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + '\n')
    print(json.dumps({k: summary[k] for k in ('rows', 'scripts', 'summary_rows', 'choice_groups', 'output_bytes', 'sha256', 'name_policy')}, ensure_ascii=False))
if __name__ == '__main__':
    main()
