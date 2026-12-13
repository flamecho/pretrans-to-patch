raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from continue_native_v011 import *

def main():
    rows = [json.loads(x) for x in (BUILD11 / 'translation_frozen.jsonl').read_text(encoding='utf-8').splitlines()]
    changes = []
    for r in rows:
        for k in list(r):
            if not k.startswith('projected_') or not isinstance(r[k], str):
                continue
            old = r[k]
            new = old
            if '"' in new:
                opening = True
                result = []
                for c in new:
                    if c == '"':
                        result.append('“' if opening else '”')
                        opening = not opening
                    else:
                        result.append(c)
                new = ''.join(result)
            if '\n' in new or '\r' in new:
                new = new.replace('\r', '').replace('\n', '')
            if new != old:
                r[k] = new
                changes.append({'selector': r['record_selector'], 'field': k, 'before': old, 'after': new, 'reason': 'Chinese quote typography / donor line separators removed before wrapping'})
    out = BUILD11 / 'translation_frozen_v012.jsonl'
    out.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in rows)), encoding='utf-8')
    save_json(BUILD11 / 'wording_revision_v012.json', changes)
    print('Frozen typography changes', len(changes))
if __name__ == '__main__':
    main()
