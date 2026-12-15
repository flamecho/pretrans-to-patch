"""Translation decisions, kept separate from soft-wrap preparation."""
import _ptp_source_config_895dfa7731 as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import collections
import csv
import hashlib
import importlib.util
import io
import json
import re
import sqlite3
from audit_surfaces import dump, progress
from csr_native import WORK
LOCALIZE_SUPPLEMENT = _ptp_config.value('localize_supplement_46860a024b')
UI_TRANSLATIONS = _ptp_config.value('ui_translations_5c2b189969')
STORY_PROOFREADING = _ptp_config.value('story_proofreading_126f44b108')

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    spec = importlib.util.spec_from_file_location('historical_names', WORK.parent / 'tools/build_akuyaku_patch.py')
    old = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)
    names = old.NAME_TRANSLATIONS.copy()
    db = sqlite3.connect(f"file:{(WORK / 'translation.sqlite').as_posix()}?mode=ro", uri=True)
    norm = collections.defaultdict(set)
    for source, raw in db.execute('select source,machineTrans from artificialtrans'):
        target = json.loads(raw or '{}').get('rengong')
        if target:
            norm[re.sub('[ \t\u3000]', '', source)].add(target)
    ledger = json.loads((WORK / 'strict_text_ledger_candidates.json').read_text(encoding='utf-8'))
    proofreading = []
    for r in ledger:
        if r['match'] == 'missing':
            assert not re.search('[\\w\\u3040-\\u9fff]', r['source'])
            target = r['source']
            provenance = 'source_punctuation_preserved'
        else:
            assert len(r['target_candidates']) == 1
            target = r['target_candidates'][0]
            provenance = 'supplied_donor_unproofread_MT'
        if (r['file'], r['index']) == ('adv102.CSR', 707):
            assert target.count('「') == 4 and target.count('」') == 0
            before = target
            parts = target.split('「')
            target = parts[0] + '「' + parts[1] + '」' + parts[2] + '「' + parts[3] + '」' + parts[4]
            provenance = 'supplied_donor_with_model_quote_proofreading'
            r['proofreading_note'] = 'Two inner thoughts had four opening quotes in donor/source; corrected closing marks before final wording freeze.'
            proofreading.append({'file': r['file'], 'index': r['index'], 'before': before, 'after': target, 'reason': r['proofreading_note']})
        if (r['file'], r['index']) in STORY_PROOFREADING:
            before = target
            old_fragment, new_fragment = STORY_PROOFREADING[r['file'], r['index']]
            assert target.count(old_fragment) == 1, (r['file'], r['index'], target)
            target = target.replace(old_fragment, new_fragment)
            provenance = 'supplied_donor_with_model_simplified_character_proofreading'
            r['proofreading_note'] = 'Context-confirmed residual traditional character corrected before wording freeze; no blanket conversion.'
            proofreading.append({'file': r['file'], 'index': r['index'], 'before': before, 'after': target, 'reason': r['proofreading_note']})
        if r['name_id'] not in (None, 0, 97, 98):
            left, right = ('「', '」') if r['op'] == [6, 1] else ('（', '）')
            if (r['file'], r['index']) == ('adv110.CSR', 265):
                assert target == '说着，哈尔特奈兹大人牵起了我的手。'
                r['boundary_note'] = 'Donor omits export quotes for narrative wording; native consumer still supplies its own quotes. Retain body unchanged.'
            else:
                assert target.startswith(left) and target.endswith(right), (r, target)
                target = target[1:-1]
        assert not any((ord(c) < 32 for c in target))
        r['target'] = target
        r['provenance'] = provenance
        r['match_review'] = 'full Japanese source keyed; native speaker state verified; exact or unique whitespace-only normalized source; punctuation-only gaps retained'
        del r['target_candidates']
    dump('frozen_story.json', ledger)
    assert len(proofreading) == 7
    dump('translation_proofreading.json', {'records': proofreading, 'traditional_residual_records': 6, 'quotation_records': 1, 'retained_context_sensitive_character': '覆 in 覆上双唇 remains unchanged; OpenCC suggestions are not automatic corrections.'})
    tables = {}
    supplements = []
    for filename in ('localize.csv', 'album_data.csv', 'localize_name.csv'):
        rows = list(csv.DictReader(io.StringIO((WORK / 'romfs/Data/StreamingAssets' / filename).read_text(encoding='utf-8-sig'))))
        entries = []
        for i, row in enumerate(rows):
            source = row['Jp']
            mode = 'supplied_donor_unproofread_MT'
            if filename == 'localize_name.csv':
                target = names[row['ID']]
                mode = 'model_supplement_consistent_with_donor_terms'
            elif filename == 'localize.csv' and row['ID'] in LOCALIZE_SUPPLEMENT:
                target = LOCALIZE_SUPPLEMENT[row['ID']]
                mode = 'model_supplement'
            else:
                candidates = norm[re.sub('[ \t\u3000]', '', source)]
                assert len(candidates) == 1, (filename, source)
                target = next(iter(candidates))
            assert sorted(re.findall('\\{\\d+\\}', source)) == sorted(re.findall('\\{\\d+\\}', target))
            entry = {'row': i, 'key': row.get('ID', str(i)), 'source': source, 'target': target, 'provenance': mode}
            entries.append(entry)
            if mode.startswith('model'):
                supplements.append({'surface': filename, **entry})
        tables[filename] = entries
    dump('frozen_tables.json', tables)
    ui = json.loads((WORK / 'ui_all_string_candidates.json').read_text(encoding='utf-8'))
    for row in ui:
        row['source'] = row.pop('text')
        row['target'] = UI_TRANSLATIONS[row['source']]
        if row['game_object'] == 'NameText':
            row['target'] = names['1']
        if row['game_object'] == 'Placeholder' and row['source'] == 'アリア':
            row['target'] = '名字'
        row['provenance'] = 'model_supplement'
    dump('frozen_ui.json', ui)
    native = _ptp_config.value('native_b726571f10')
    all_literals = json.loads((WORK / 'metadata_literals.json').read_text(encoding='utf-8'))
    caption_map = {r['source']: r['target'] for r in tables['album_data.csv']}
    caption_map['愛おしい我儘'] = caption_map.get('愛おしい我儘', '令人怜爱的任性')
    native_rows = []
    for r in all_literals:
        idx = r['index']
        source = r['text']
        target = None
        role = None
        if idx in native:
            target = native[idx]
            role = 'default_name' if idx in (3968, 4004) else 'native_label_or_fallback'
            if ';' in source:
                target = source.rsplit(';', 1)[0] + ';' + target
        elif 329 <= idx <= 358:
            number = re.search('([１２３４])$', source)[1]
            target = source.rsplit(';', 1)[0] + ';问候语音' + str('１２３４'.index(number) + 1)
            role = 'native_voice_label_fallback'
        elif ';' in source and ',stm' in source:
            head, tail = source.split(';', 1)
            jp, sep, keys = tail.partition(',')
            assert jp in caption_map, jp
            target = head + ';' + caption_map[jp] + sep + keys
            role = 'native_album_caption_fallback'
        if target is not None and target != source:
            native_rows.append({'index': idx, 'source': source, 'target': target, 'role': role, 'provenance': 'model_supplement_or_CSV_consistent_fallback'})
    dump('frozen_native.json', native_rows)
    dump('translation_supplements.json', {'tables': supplements, 'ui': ui, 'native': native_rows})
    approval = {'approved_at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'), 'user_message': '可以', 'meaning': 'Approve ten-character preview mapping L→Light/M→Regular/B→Bold/EB→Heavy; proceed with patch production; final acceptance not yet given', 'mapping': {x: y for x, y in [('L', 'Light'), ('M', 'Regular'), ('B', 'Bold'), ('EB', 'Heavy')]}, 'font_sha256': {w: sha(WORK.parent / f'resources/fonts/Akuyaku-SourceHanSans-2.005R-20261205/SourceHanSansSC-{w}.otf') for w in ('Light', 'Regular', 'Bold', 'Heavy')}, 'preview_sha256': {p.name: sha(p) for p in (WORK / 'font_previews').glob('*.png')}, 'runtime_tested': False}
    if (WORK / 'font_approval.json').exists():
        previous = json.loads((WORK / 'font_approval.json').read_text(encoding='utf-8'))
        for key in ('mapping', 'font_sha256', 'preview_sha256'):
            assert previous[key] == approval[key]
    else:
        dump('font_approval.json', approval)
    dump('frozen_text_hashes.json', {fn: sha(WORK / fn) for fn in ('frozen_story.json', 'frozen_tables.json', 'frozen_ui.json', 'frozen_native.json')})
    print({'story': len(ledger), 'punctuation_retained': sum((r['provenance'] == 'source_punctuation_preserved' for r in ledger)), 'tables': {k: len(v) for k, v in tables.items()}, 'ui': len(ui), 'native': len(native_rows)})
    progress(f"{_ptp_config.value('text_data_694f585d83')}{len(native_rows)}项原生默认名/标签独立盘点，含SpecialMain无存档后备常量。未作全文人工精校；后续排版仅变动软换行。")
if __name__ == '__main__':
    main()
