"""Freeze donor-derived wording separately from all later soft-wrap edits."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections
import json
import re
from pathlib import Path
from translation_data import BODY_OVERRIDES, GLOSSARY, MACRO_BODY_OVERRIDES, NAME_OVERRIDES
WORK = Path(__file__).resolve().parents[1]
MACROS = {'#NAME[1]': '立花', '#NAME[2]': '夏美'}

def simplify_terms(text):
    for source, target in GLOSSARY.items():
        text = text.replace(source, target)
    return text

def main():
    plan = WORK / 'analysis/text_plan'
    raw = [json.loads(line) for line in (plan / 'typed_donor_records.jsonl').open(encoding='utf-8')]
    orthography = {r['line']: r for r in json.loads((plan / 'reviewed_orthography.json').read_text(encoding='utf-8'))}
    candidates = json.loads((plan / 'name_candidates.json').read_text(encoding='utf-8'))
    names = {key: simplify_terms(pairs[0][0]) for key, pairs in candidates.items()}
    names.update(NAME_OVERRIDES)
    names[''] = ''
    number_map = {i: i - 65248 for i in range(65296, 65306)}
    number_map.update({i: i - 65248 for i in range(65313, 65339)})
    for source, target in names.items():
        target = target.translate(number_map)
        for macro, default in MACROS.items():
            n = source.count(macro)
            if n:
                assert target.count(default) == n, (source, target, macro)
                target = target.replace(default, macro)
            assert target.count(macro) == n
        names[source] = target
    result, corrections, errors = ([], [], [])
    override_lines = set()
    for record in raw:
        r = dict(record)
        source_name = r['source_name']
        donor = r['donor_target'].replace('\n', '').replace('\r', '')
        if source_name:
            prefix = r['donor_name_prefix']
            if prefix:
                assert donor.startswith(prefix)
                body = donor[len(prefix):]
            else:
                assert r['line'] == 10500 and donor.startswith('绮龙')
                body = donor[len('绮龙'):] + '」'
                corrections.append({'line': r['line'], 'reason': "retain source's closing quote on an intentionally open-start message", 'before': donor, 'after_body': body})
        else:
            body = donor
        before = body
        body = simplify_terms(body)
        if r['line'] in BODY_OVERRIDES:
            body = BODY_OVERRIDES[r['line']]
            corrections.append({'line': r['line'], 'reason': "donor omitted source's dialogue closing quote", 'before': before, 'after_body': body})
        if r['line'] in MACRO_BODY_OVERRIDES:
            body = MACRO_BODY_OVERRIDES[r['line']]
            override_lines.add(r['line'])
            corrections.append({'line': r['line'], 'reason': 'source name macro omitted, duplicated or mistranslated in donor; reviewed against exact Japanese', 'source': r['source_body'], 'before': before, 'after_body': body})
        else:
            for macro, default in MACROS.items():
                n = r['source_body'].count(macro)
                if n:
                    if body.count(default) != n:
                        errors.append({'line': r['line'], 'reason': 'unresolved macro count', 'macro': macro, 'body': body, 'source': r['source_body']})
                    else:
                        body = body.replace(default, macro)
        if r['line'] in orthography:
            change = orthography[r['line']]
            assert body == change['expected']
            body = change['target']
            corrections.append({'line': r['line'], 'reason': change['reason'], 'before': change['expected'], 'after_body': body})
        for macro in MACROS:
            if body.count(macro) != r['source_body'].count(macro):
                errors.append({'line': r['line'], 'reason': 'macro count mismatch', 'macro': macro})
        if re.search('[ぁ-ゖァ-ヺ\\ufffd]', body):
            errors.append({'line': r['line'], 'reason': 'remaining kana or replacement character', 'body': body})
        for left, right in (('「', '」'), ('『', '』')):
            if source_name and r['source_body'].startswith(left) and (not body.startswith(left)):
                errors.append({'line': r['line'], 'reason': 'opening quote missing', 'body': body})
            if source_name and r['source_body'].endswith(right) and (not body.endswith(right)):
                errors.append({'line': r['line'], 'reason': 'closing quote missing', 'body': body})
        r.update(translation_name=names[source_name], translation_body=body, wording_frozen=True, provenance='supplied SQLite rengong (unproofread MT); exact/whitespace match; model terminology/macro supplements separately recorded')
        result.append(r)
    assert override_lines == set(MACRO_BODY_OVERRIDES)
    (plan / 'freeze_errors.json').write_text(json.dumps(errors, ensure_ascii=False, indent=2), encoding='utf-8')
    (plan / 'reviewed_names.json').write_text(json.dumps(names, ensure_ascii=False, indent=2), encoding='utf-8')
    (plan / 'wording_corrections.json').write_text(json.dumps(corrections, ensure_ascii=False, indent=2), encoding='utf-8')
    if errors:
        print(json.dumps({'errors': len(errors), 'examples': errors[:20]}, ensure_ascii=False, indent=2))
        raise SystemExit(1)
    path = plan / 'wording_frozen.jsonl'
    with path.open('w', encoding='utf-8') as stream:
        for row in result:
            stream.write(json.dumps(row, ensure_ascii=False) + '\n')
    summary = {'rows': len(result), 'names': len(names) - 1, 'macro_body_corrections': len(override_lines), 'remaining_kana': 0, 'macro_count_errors': 0, 'wording_frozen': True, 'corrections': len(corrections), 'max_body_characters': max(map(lambda r: len(r['translation_body']), result))}
    (plan / 'freeze_summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
