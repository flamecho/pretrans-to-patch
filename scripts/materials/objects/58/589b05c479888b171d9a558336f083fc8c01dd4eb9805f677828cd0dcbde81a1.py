"""Freeze context-reviewed CSV wording independently of later line wrapping."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2defc25e90 as _ptp_config
from pathlib import Path
import json
import sys
from collections import Counter
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK))
from intake_grimmdc import REPORT, save
draft = json.loads((WORK / 'auxiliary_direct_translations.json').read_text('utf-8'))
locations = json.loads((REPORT / 'auxiliary-csv-candidates.json').read_text('utf-8'))
rows = []
for source in locations:
    member, row, field = (source['member'], source['row'], source['field'])
    if source['status'] == 'candidate':
        values = {entry['translation'] for entry in source['candidates']}
        assert len(values) == 1
        target = next(iter(values))
        provenance = {'type': 'supplied_sqlite_rengong', 'ids': [entry['id'] for entry in source['candidates']], 'source_notice': 'Unproofread machine translation as declared by supplied archive.'}
    elif member == 'extra/item.csv':
        target = draft['item_rows'][row][field]
        provenance = {'type': 'assistant_direct_translation', 'external_translation_api': False}
    elif member == 'extra/scene.csv':
        target = draft['scene_titles_by_row'][str(row)]
        provenance = {'type': 'assistant_direct_translation', 'external_translation_api': False}
    elif member == 'extra/special.csv':
        target = draft['special_page_prompt']
        provenance = {'type': 'assistant_direct_translation', 'external_translation_api': False}
    else:
        raise ValueError(source['selector'])
    assert isinstance(target, str) and target and ('�' not in target)
    if provenance['type'] == 'assistant_direct_translation':
        target = target.replace('哈梅伦', '哈梅尔').replace(_ptp_config.value('original_text_0229e50428'), _ptp_config.value('replacement_text_f2ccbdfc2f'))
        if member == 'extra/item.csv' and row == 7 and (field == 1):
            target = '莱因哈特瓦尔德的偶像——荆棘公主那令人害羞的素描。稀有商品！'
    rows.append({'selector': source['selector'], 'member': member, 'row': row, 'field': field, 'source': source['source'], 'frozen_translation': target, 'provenance': provenance, 'reviewed': True, 'review_basis': 'Japanese field meaning, typed item/replay/prompt context, and story donor terminology.', 'layout_pending': True})
assert len(rows) == 226 and len({row['selector'] for row in rows}) == 226
(WORK / 'auxiliary-frozen-translations.jsonl').write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in rows)), encoding='utf-8')
summary = {'visible_locations': len(rows), 'counts': dict(Counter((row['provenance']['type'] for row in rows))), 'font_preview_approved': False, 'native_resources_modified': False, 'terminology_checks': ['ハーメルン→哈梅尔', 'ブリュンヒルデ→布伦希德', 'ラインハルトヴァルト→莱因哈特瓦尔德（城镇）'], 'layout_pending': True}
save(REPORT / 'auxiliary-wording-freeze.json', summary)
print(json.dumps(summary, ensure_ascii=False, indent=2))
