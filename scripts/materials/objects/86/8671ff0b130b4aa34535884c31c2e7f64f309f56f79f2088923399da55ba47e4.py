raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from continue_native_v011 import *

def main():
    rows = [json.loads(x) for x in (BUILD11 / 'translation_frozen_v012.jsonl').read_text(encoding='utf-8').splitlines()]
    selected = {}
    for row in rows:
        if row['kind'] in ('choice', 'choice_prompt', 'dictionary'):
            selected.setdefault(row['kind'], []).append(row)
    save_json(BUILD11 / 'non_script_records.json', selected)
    print('Non-script:', {k: len(v) for k, v in selected.items()})
    print('Kinds:', dict(collections.Counter((r['kind'] for r in rows))))
    for kind, values in selected.items():
        print(kind, json.dumps(values[0], ensure_ascii=False))
    inv = json.loads((BUILD11 / 'markup_inventory.json').read_text(encoding='utf-8'))
    (BUILD11 / 'markup_compact.txt').write_text('\n'.join((f"{i}\t{r['type']}\t{r['base']}\t{r.get('reading', '')}\t{r['count']}" for i, r in enumerate(inv))), encoding='utf-8')
    pending = json.loads((BUILD11 / 'layout_pending.json').read_text(encoding='utf-8'))
    (BUILD11 / 'layout_review_compact.txt').write_text('\n'.join((f"{i}\t{r['selector'][0]}:{r['selector'][1]}\t{r['text']}" for i, r in enumerate(pending))), encoding='utf-8')
    consumers = json.loads((BUILD11 / 'text_consumers.json').read_text(encoding='utf-8'))
    (BUILD11 / 'visible_tmp_compact.txt').write_text('\n'.join((f"{r['member']}:{r['path_id']} {'/'.join(r['ancestry'][:5])} {r['tree'].get('m_text')!r} size={r['tree'].get('m_fontSize')} font={r['tree'].get('m_fontAsset')}" for r in consumers if 'm_text' in r['tree'])), encoding='utf-8')
    previews = json.loads((EVIDENCE / 'texture_previews.json').read_text(encoding='utf-8'))
    print('Preview type', type(previews).__name__)
    print(json.dumps(previews[:2] if isinstance(previews, list) else dict(list(previews.items())[:2]), ensure_ascii=False)[:4000])
    progress('Resumed v013: previous text writer readback passed; 241 layout and 1087 markup cases remain; no release package yet.')
if __name__ == '__main__':
    main()
