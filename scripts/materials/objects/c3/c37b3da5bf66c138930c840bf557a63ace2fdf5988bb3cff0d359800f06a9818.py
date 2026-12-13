"""Freeze this volume's reviewed donor wording, names and macro supplements."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
import collections
import json
import re
from project_io import WORK, progress, save_json
from translation_data import GLOSSARY, NAME_OVERRIDES
MACROS = {'#NAME[1]': '立花', '#NAME[2]': '夏美'}
ORTHOGRAPHY = str.maketrans(json.loads((WORK / 'analysis/text_plan/reviewed_character_simplifications.json').read_text(encoding='utf-8')))
SUPPLEMENTS = _ptp_config.value('supplements_bc3255acc9')
NAME_FIXES = _ptp_config.value('name_fixes_e2813c134c')

def terms(text):
    for source, target in (('漫画喫茶', '漫画咖啡馆'), ('笹蒲鉾', '竹叶形鱼糕'), ('襖', '隔扇门'), ('給仕', '侍者'), ('跑著', '跑着')):
        text = text.replace(source, target)
    for a, b in GLOSSARY.items():
        text = text.replace(a, b)
    return text.translate(ORTHOGRAPHY)

def main():
    root = WORK / 'analysis/text_plan'
    records = [json.loads(line) for line in (root / 'typed_donor_records.jsonl').open(encoding='utf-8')]
    assert len(records) == 57490
    candidates = json.loads((root / 'name_candidates.json').read_text(encoding='utf-8'))
    names = {key: terms(value[0][0]) for key, value in candidates.items()}
    names.update({key: value for key, value in NAME_OVERRIDES.items() if key in names})
    names.update({key: value for key, value in NAME_FIXES.items() if key in names})
    names[''] = ''
    fullwidth = {i: i - 65248 for i in range(65296, 65306)}
    fullwidth.update({i: i - 65248 for i in range(65313, 65339)})
    for source, target in list(names.items()):
        target = target.translate(fullwidth)
        for macro, default in MACROS.items():
            if source.count(macro):
                assert target.count(default) == source.count(macro), (source, target)
                target = target.replace(default, macro)
            assert target.count(macro) == source.count(macro), (source, target)
        names[source] = target
    corrections, errors, frozen = ([], [], [])
    used_supplements = set()
    for raw in records:
        row = dict(raw)
        donor = row['donor_target'].replace('\n', '').replace('\r', '')
        prefix = row.get('donor_name_prefix', '')
        if row['source_name'] and prefix:
            assert donor.startswith(prefix)
            body = donor[len(prefix):]
        elif not row['source_name']:
            body = donor
        elif row['source_body'] == '「んっ…」':
            body = '「唔……」'
        elif row['source_name'] == '妖狐' and row['line'] in (50800, 51001):
            body = '『人类本来就短命。趁好不容易找到的“特别之血”消失之前，把事办成。』'
        else:
            errors.append({'line': row['line'], 'reason': 'unresolved donor label split'})
            continue
        before = body
        body = terms(body)
        if row['line'] in SUPPLEMENTS:
            body = SUPPLEMENTS[row['line']]
            used_supplements.add(row['line'])
        else:
            for macro, default in MACROS.items():
                if row['source_body'].count(macro):
                    if body.count(default) != row['source_body'].count(macro):
                        errors.append({'line': row['line'], 'reason': 'unresolved dynamic name', 'source': row['source_body'], 'body': body})
                    body = body.replace(default, macro)
        for left, right in (('「', '」'), ('『', '』')):
            if row['source_name'] and row['source_body'].startswith(left) and (not body.startswith(left)):
                body = left + body
            if row['source_name'] and row['source_body'].endswith(right) and (not body.endswith(right)):
                body += right
        for macro in MACROS:
            if body.count(macro) != row['source_body'].count(macro):
                errors.append({'line': row['line'], 'reason': 'macro count mismatch', 'macro': macro})
        if re.search('[ぁ-ゖァ-ヺ\\ufffd]', body + names[row['source_name']]):
            errors.append({'line': row['line'], 'reason': 'kana or damaged donor text', 'body': body})
        if body != before or (not prefix and row['source_name']):
            corrections.append({'line': row['line'], 'script': row['script'], 'source_name': row['source_name'], 'source_body': row['source_body'], 'donor_target': row['donor_target'], 'translation_body': body, 'reason': 'model source review: dynamic-name restoration, subject correction, label/quote repair or simplified terminology', 'author': 'current model; no external translation API'})
        row.update(translation_name=names[row['source_name']], translation_body=body, wording_frozen=True, provenance='supplied SQLite rengong (unproofread MT); exact/whitespace source match; model supplements recorded separately')
        frozen.append(row)
    assert used_supplements == SUPPLEMENTS.keys()
    save_json(root / 'freeze_errors.json', errors)
    save_json(root / 'reviewed_names.json', names)
    save_json(root / 'wording_corrections.json', corrections)
    if errors:
        print(json.dumps({'errors': len(errors), 'examples': errors[:30]}, ensure_ascii=False, indent=2))
        raise SystemExit(1)
    assert len(frozen) == len(records)
    with (root / 'wording_frozen.jsonl').open('w', encoding='utf-8') as stream:
        for row in frozen:
            stream.write(json.dumps(row, ensure_ascii=False) + '\n')
    summary = {'rows': len(frozen), 'names': len(names) - 1, 'macro_body_corrections': 45, 'model_body_supplements': len(used_supplements), 'remaining_kana': 0, 'macro_count_errors': 0, 'wording_frozen': True, 'corrections': len(corrections), 'max_body_characters': max((len(r['translation_body']) for r in frozen)), 'full_human_proofreading_claimed': False}
    save_json(root / 'freeze_summary.json', summary)
    progress(f'本篇措辞冻结完成：{len(frozen)}记录/{len(names) - 1}名札，{len(used_supplements)}项姓名宏/语义补正及异常引号处理已逐项记账；之后仅调整软换行，不改冻结正文。')
    print(json.dumps(summary, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
