raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from continue_native_v011 import *
from script_writer_v011 import RUBY
from extract_project import unquote

def main():
    rows = [json.loads(x) for x in (BUILD11 / 'translation_frozen_v012.jsonl').read_text(encoding='utf-8').splitlines()]
    spans = []
    for r in rows:
        if r['kind'] not in ('dialogue', 'novel_segment'):
            continue
        source = r['source_text']
        hits = []
        for m in RUBY.finditer(source):
            hits.append({'start': m.start(), 'end': m.end(), 'type': 'ruby', 'base': m[1], 'reading': m[2]})
        for m in re.finditer('\\$([^$]*)\\$', source):
            hits.append({'start': m.start(), 'end': m.end(), 'type': 'dictionary', 'base': RUBY.sub('\\1', m[1]), 'reading': ''})
        for h in sorted(hits, key=lambda h: (h['start'], h['end'])):
            spans.append({'selector': r['record_selector'], 'source': source, 'translation': r['projected_body'], **h})
    rewords = json.loads((BUILD11 / 'reword_analysis.json').read_text(encoding='utf-8'))
    zh = []
    for start in (0, 100, 200, 300):
        zh.extend((BUILD11 / f'reword_zh_{start:03}.txt').read_text(encoding='utf-8').splitlines())
    for r, target in zip(rewords, zh):
        source = unquote(r['args'][-1])
        selector = {'script': r['script'], 'source_line': r['line'], 'command': 'REWORD'}
        for m in RUBY.finditer(source):
            spans.append({'selector': selector, 'source': source, 'translation': target, 'start': m.start(), 'end': m.end(), 'type': 'ruby', 'base': m[1], 'reading': m[2]})
        for m in re.finditer('\\$([^$]*)\\$', source):
            spans.append({'selector': selector, 'source': source, 'translation': target, 'start': m.start(), 'end': m.end(), 'type': 'dictionary', 'base': RUBY.sub('\\1', m[1]), 'reading': ''})
    save_json(BUILD11 / 'markup_occurrences_v013.json', spans)
    (BUILD11 / 'markup_occurrences_compact_v013.txt').write_text('\n'.join((f"{i}\t{r['type']}\t{r['base']}\t{r['reading']}\t{r['translation']}" for i, r in enumerate(spans))), encoding='utf-8')
    print('Spans', len(spans), dict(collections.Counter((r['type'] for r in spans))))
    for i, r in enumerate(spans):
        if '足' in r['base'] or r['base'] == 'い】':
            print(i, json.dumps(r, ensure_ascii=False))
    import native_evidence as n
    image, segs = n.nso_image(WORK / 'update.nso')
    import struct
    print('Name config rodata', image[79626896:79626904].hex(), struct.unpack_from('<2I', image, 79626896))
    save_json(BUILD11 / 'native_name_limit_evidence_v013.json', {'method': 'App.InputName.ShowKeyboard', 'address': '0x1d74ba0', 'config_address': '0x4bf0290', 'pair': list(struct.unpack_from('<2I', image, 79626896)), 'interpretation_pending': True})
if __name__ == '__main__':
    main()
