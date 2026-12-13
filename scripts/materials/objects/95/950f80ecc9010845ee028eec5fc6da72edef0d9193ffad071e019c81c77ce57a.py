"""Freeze translations separately from layout, with explicit donor/macro provenance."""
import _ptp_source_config_ff0a6e10c6 as _ptp_config
from collections import Counter
import json
from pathlib import Path
import re
import sys
WORK = Path(__file__).resolve().parent.parent
CONTROL = re.compile('#[A-Za-z_]+\\[[^\\]]*\\]')

def compact(text):
    return re.sub('\\s+', '', text)

def load_authored():
    result = {}
    for row in (WORK / 'sources/supplement_authored.tsv').read_text(encoding='utf-8').splitlines():
        if not row.strip():
            continue
        source, target = row.split('\t')
        result[compact(source)] = target
    return result
NAMES = _ptp_config.value('names_5a1ec68697')
GEMS = _ptp_config.value('gems_30ba58e1d5')
DEBUG = _ptp_config.value('debug_44f5b26ca7')
BGM = _ptp_config.value('bgm_4ef45ceb01')

def generated_authored(source):
    key = compact(source)
    if key in DEBUG:
        return DEBUG[key]
    if re.fullmatch('[０-９]+」?', key) or set(key) == {'福'}:
        return key
    if key.startswith('#Scale[') and key.endswith('倍'):
        return source.strip()
    if key == 'プロローグ':
        return '序章'
    if key.startswith('エピローグ'):
        return '尾声\u3000' + NAMES[key[len('エピローグ'):]]
    if key.startswith('第'):
        target = key
        for source_name, target_name in NAMES.items():
            target = target.replace(source_name, target_name)
        return target
    if key.startswith('BGM') or key.startswith('ループBGM'):
        target = source.replace(_ptp_config.value('original_text_034b55511e'), _ptp_config.value('replacement_text_60240b412b'))
        for term, translated in BGM.items():
            target = target.replace(term, translated)
        target = target.replace(_ptp_config.value('original_text_ef0c3f9dae'), _ptp_config.value('replacement_text_aa2b38c1ee')).replace(_ptp_config.value('original_text_020f230165'), _ptp_config.value('replacement_text_a73f67492f'))
        target = target.replace(_ptp_config.value('original_text_644850b010'), _ptp_config.value('replacement_text_4c142c154b')).replace(_ptp_config.value('original_text_f4c521b8a0'), _ptp_config.value('replacement_text_f33914f556'))
        return target
    return None

def restore_names(source, target):
    macros = re.findall('#Name\\[\\d+\\]', source)
    if not macros:
        return target
    if source == '「あ……。\u3000#Name[1]……#Name[0]#Name[1]、です」':
        return '「啊……#Name[1]……我叫#Name[0]#Name[1]」'
    for macro, native in (('#Name[0]', '月代'), ('#Name[1]', '满')):
        if native in target:
            assert target.count(native) == macros.count(macro), (source, target, macro)
            target = target.replace(native, macro)
    assert re.findall('#Name\\[\\d+\\]', target) == macros, (source, target)
    return target
TERMS = _ptp_config.value('terms_284a09b7c4')

def restore_colors(source, target):
    terms = re.findall('#Color\\[5\\](.*?)#Color\\[0\\]', source)
    if not terms or '#Color[' in target:
        return target
    placements = []
    for term in terms:
        choices = TERMS.get(term, [])
        hits = [(target.index(t), t) for t in choices if t in target]
        assert hits, ('color term not found', term, source, target)
        at, translated = min(hits)
        placements.append((at, translated))
    assert [p[0] for p in placements] == sorted((p[0] for p in placements)), ('color order differs', source, target, placements)
    for at, term in reversed(placements):
        target = target[:at] + '#Color[5]' + term + '#Color[0]' + target[at + len(term):]
    return target

def main():
    authored = load_authored()
    groups = [json.loads(row) for row in (WORK / 'reports/visible_script_groups.jsonl').read_text(encoding='utf-8').splitlines()]
    repairs = {r['id']: r['translation'] for r in json.loads((WORK / 'reports/donor_repairs_authored.json').read_text(encoding='utf-8'))}
    missing = []
    errors = []
    for g in groups:
        source = g['source']
        key = compact(source)
        target = authored.get(key)
        if target is not None:
            method = 'authored_supplement'
        elif g['role'] == 'speaker' and source.startswith('#Name['):
            target, method = (source, 'preserved_dynamic_speaker')
        elif 'target_candidate' in g:
            targets = [repairs.get(r['id'], r['target']) for r in g['donor_candidates']]
            assert len(set(targets)) == 1
            target, method = (targets[0], 'donor_normalized_source_match')
        else:
            target = generated_authored(source)
            method = 'authored_structured_label'
        if target is None:
            missing.append(g)
            continue
        if 'カルミナ' in source and method.startswith('authored'):
            target = target.replace('卡尔米纳', '卡尔米娜')
        if g['role'] == 'speaker':
            target = target.replace('废石', '屑石')
        try:
            scales = re.findall('#Scale\\[[^]]*\\]', source)
            if len(scales) == 3 and len(set(scales)) == 1:
                tag = scales[0]
                target = tag + '「总觉得醒来时不清爽，' + tag + '所以脑袋一直迷迷糊糊的。' + tag + '现在反倒清醒得很」'
            target = restore_names(source, target)
            target = restore_colors(source, target)
            assert CONTROL.findall(source) == CONTROL.findall(target), ('controls', source, target)
            assert not any((c in target for c in ('�', '\u2060', '\x00'))), (source, target)
        except AssertionError as exc:
            errors.append(dict(id=g['id'], source=source, target=target, issue=str(exc)))
            continue
        g['target_frozen'] = target
        g['translation_method'] = method
    for name, value in (('translation_missing.json', missing), ('translation_errors.json', errors)):
        (WORK / 'reports' / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    done = [g for g in groups if 'target_frozen' in g]
    (WORK / 'reports/translations_frozen.jsonl').write_text(''.join((json.dumps(g, ensure_ascii=False) + '\n' for g in done)), encoding='utf-8')
    print(json.dumps(dict(frozen=len(done), missing=len(missing), errors=len(errors), methods=dict(Counter((g['translation_method'] for g in done)))), ensure_ascii=False, indent=2))
    for row in missing[:10]:
        print('MISSING', row['id'], row['source'])
    for row in errors[:10]:
        print('ERROR', row)
if __name__ == '__main__':
    main()
