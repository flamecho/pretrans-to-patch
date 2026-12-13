"""Verify the three direct-translation ledgers and freeze final field wording."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_0a3046901b as _ptp_config
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys
import UnityPy
WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK / 'scripts'))
from inspect_baseline import progress
from prepare_release_text import path_get
MARKERS = re.compile('[㌣㌫㍊]')

def paragraphs(text):
    return re.split('\\r?\\n\\r?\\n', text)

def main():
    source = json.loads((WORK / 'reports/main_monologue_source.json').read_text(encoding='utf-8'))
    translations, inputs = ({}, [])
    for span in ('00_31', '32_63', '64_95'):
        path = WORK / f'reports/manual_monologue_{span}.json'
        raw = path.read_bytes()
        inputs.append({'file': path.name, 'sha256': hashlib.sha256(raw).hexdigest()})
        rows = json.loads(raw)
        assert len(rows) == 32
        for row in rows:
            assert row['index'] not in translations
            translations[row['index']] = row
    assert set(translations) == set(range(96))
    marker_count, paragraph_count = (0, 0)
    for row in source:
        translated = translations[row['index']]
        digest = hashlib.sha256((row['title'] + '\x00' + row['text']).encode('utf-8')).hexdigest()
        assert row['source_sha256'] == translated['source_sha256'] == digest
        a, b = (paragraphs(row['text']), paragraphs(translated['text']))
        assert len(a) == len(b), row['index']
        for before, after in zip(a, b):
            assert MARKERS.findall(before) == MARKERS.findall(after), row['index']
            assert bool(before.strip()) == bool(after.strip()), row['index']
        assert not re.search('[ぁ-ゖァ-ヺ]', translated['title'] + translated['text']), row['index']
        marker_count += len(MARKERS.findall(row['text']))
        paragraph_count += len(a)
    env = UnityPy.load(str(WORK / 'baseline/Data/data.unity3d'))
    obj = next((o for o in env.objects if o.assets_file.name == 'resources.assets' and o.path_id == 112))
    current = json.loads(obj.read().m_Script, strict=False)
    plans = json.loads((WORK / 'reports/supplement_field_plan.json').read_text(encoding='utf-8'))
    lookup = {(r['bundle'], r['file'], r['id'], tuple(r['path'])): r for r in plans}
    direct, kept = ([], [])
    for row in source:
        i = row['index']
        assert current['data'][i]['title'] == row['title']
        assert current['data'][i]['text'] == row['text']
        for field in ('title', 'text'):
            key = ('Data/data.unity3d', 'resources.assets', 112, ('data', i, field))
            if key in lookup and (not (i == 7 and field == 'title')):
                kept.append(lookup[key])
                continue
            target = translations[i][field]
            if target == current['data'][i][field]:
                continue
            entry = {'bundle': key[0], 'file': key[1], 'id': key[2], 'asset': 'MythologyMonologue', 'kind': 'json', 'path': list(key[3]), 'source': row[field], 'current': row[field], 'target': target, 'provenance': '本模型直接补译；96项逐篇源哈希、段落与动态姓名标记核对', 'source_sha256': row['source_sha256']}
            if key in lookup:
                plans.remove(lookup[key])
                entry['provenance'] += '；纠正现有译库外甥误配，阿波罗为哈迪斯弟弟宙斯的孩子，称侄子'
            plans.append(entry)
            lookup[key] = entry
            direct.append(entry)
    corrections = []
    for row in plans:
        if '兔丸散步' in row['target']:
            before = row['target']
            row['target'] = before.replace(_ptp_config.value('original_text_bd2d7212a8'), _ptp_config.value('replacement_text_9ca1e72604'))
            corrections.append({'selector': [row['bundle'], row['file'], row['id'], row['path']], 'before': before, 'after': row['target'], 'reason': '与正文已用昵称兔麻吕统一'})
    unresolved = json.loads((WORK / 'reports/supplement_missing.json').read_text(encoding='utf-8'))
    unresolved = [r for r in unresolved if (r['bundle'], r['file'], r['id'], tuple(r['path'])) not in lookup]
    assert not unresolved, [(r.get('asset'), r['path']) for r in unresolved]
    for name, value in (('supplement_final_frozen.json', plans), ('supplement_missing_final.json', unresolved), ('late_wording_corrections.json', corrections)):
        (WORK / 'reports' / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    tables = json.loads((WORK / 'reports/final_sdf_tables.json').read_text(encoding='utf-8'))
    mapped = {chr(r['m_Unicode']) for r in tables['characters']}
    required = {c for r in plans for c in r['target'] if ord(c) >= 32 and c not in '㌣㌫㍊'}
    report = {'entries': 96, 'paragraphs': paragraph_count, 'dynamic_markers': marker_count, 'inputs': inputs, 'direct_fields_added': len(direct), 'existing_matched_titles_kept': len(kept), 'frozen_fields': len(plans), 'missing_fields': len(unresolved), 'new_sdf_characters': ''.join(sorted(required - mapped)), 'runtime_tested': False}
    (WORK / 'reports/late_translation_merge.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    progress(f'96项独白补译已独立合并：{paragraph_count}段/{marker_count}个姓名标记对应，新增{len(direct)}字段；最终字段计划{len(plans)}，未决补译0。')
if __name__ == '__main__':
    main()
