raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
from continue_native_v011 import *
from script_writer_v011 import RUBY
from opencc import OpenCC
from pypinyin import lazy_pinyin, Style
CC = OpenCC('t2s')
ALIASES = _ptp_config.value('aliases_c63443e863')

def main():
    spans = json.loads((BUILD11 / 'markup_occurrences_v013.json').read_text(encoding='utf-8'))
    rows = [json.loads(x) for x in (BUILD11 / 'translation_frozen_v012.jsonl').read_text(encoding='utf-8').splitlines()]
    table = list(csv.reader(io.StringIO((SOURCE / 'Data/StreamingAssets/Setting/DICT.csv').read_text(encoding='utf-8-sig'), newline='')))
    glossary = {}
    for r in rows:
        if r['kind'] == 'dictionary':
            glossary[RUBY.sub('\\1', table[r['record_selector']['csv_row'] - 1][1])] = r['projected_glossary_headword']
    names = {k: max(v, key=v.get) for k, v in json.loads((BUILD11 / 'speaker_translations.json').read_text(encoding='utf-8')).items()}
    names.update(_ptp_config.value('text_mapping_36911a8505'))
    resolved = []
    pending = []
    overrides = json.loads((BUILD11 / 'markup_span_overrides_v013.json').read_text(encoding='utf-8')) if (BUILD11 / 'markup_span_overrides_v013.json').exists() else {}
    for i, r in enumerate(spans):
        base = r['base']
        target = r['translation']
        candidates = []
        for p in [base, CC.convert(base), glossary.get(base), names.get(base), *ALIASES.get(base, [])]:
            if p and p not in candidates and (p in target):
                candidates.append(p)
        for suffix, zh in [('さん', '先生'), ('様', '大人')]:
            if base.endswith(suffix):
                stem = base[:-len(suffix)]
                p = names.get(stem, glossary.get(stem, ''))
                if p and p + zh in target:
                    candidates.insert(0, p + zh)
        p = overrides.get(str(i))
        if p is None and candidates:
            p = max(candidates, key=len)
        if p is None:
            pending.append({'index': i, **r})
            continue
        assert p in target and (p or not base), (i, p, target)
        annotation = ''.join(lazy_pinyin(p, style=Style.TONE, errors=lambda x: list(x)))
        semantic = _ptp_config.value('semantic_f6e3b45416')
        annotation = semantic.get(r['reading'].strip(), annotation)
        annotation = re.sub('\\s', '', annotation)
        resolved.append({'index': i, **r, 'target_base': p, 'target_reading': annotation if r['type'] == 'ruby' else ''})
    save_json(BUILD11 / 'markup_resolved_v013.json', resolved)
    save_json(BUILD11 / 'markup_unresolved_v013.json', pending)
    (BUILD11 / 'markup_unresolved_compact_v013.txt').write_text('\n'.join((f"{r['index']}\t{r['type']}\t{r['base']}\t{r['translation']}" for r in pending)), encoding='utf-8')
    print('Resolved', len(resolved), 'pending', len(pending))
    for r in pending:
        print(r['index'], r['type'], r['base'], r['translation'])
if __name__ == '__main__':
    main()
