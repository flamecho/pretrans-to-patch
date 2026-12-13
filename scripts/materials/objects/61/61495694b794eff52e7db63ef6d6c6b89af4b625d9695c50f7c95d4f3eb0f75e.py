"""Bind reviewed, directly authored translations to immutable source identities."""
import _ptp_source_config_c2377310ae as _ptp_config
import json
import re
import sqlite3
from collections import Counter
from project import WORK, save, log

def load_targets(name):
    targets = {}
    for line in (WORK / name).read_text('utf-8').splitlines():
        index, target = line.split('\t', 1)
        index = int(index)
        assert index not in targets
        assert target.strip() and '�' not in target
        targets[index] = target
    return targets

def main():
    missing = json.loads((WORK / 'script_missing_records.json').read_text('utf-8'))
    bodies = [r for r in missing if r['role'] == 'body']
    targets = load_targets('body_targets.tsv')
    assert set(targets) == set(range(len(bodies))) == set(range(455))
    with sqlite3.connect(WORK / 'translation.sqlite') as connection:
        donors = {i: {'source': source, 'target': json.loads(target)['rengong']} for i, source, target in connection.execute('SELECT id, source, machineTrans FROM artificialtrans')}
    output = {}
    donor_indices = {12: 3818, 13: 30270, 20: 38162, 84: 11696, 127: 27388, 417: 7705, 454: 12393}
    for index, record in enumerate(bodies):
        entry = {'role': 'body', 'source': record['source'], 'target': targets[index], 'provenance': 'direct_supplement_current_model', 'reason': '译库无对应正文，按本条假想情景标题/台词及角色口吻直接补译；没有调用外部翻译服务。', 'occurrences': record.get('occurrences', [record.get('record')])}
        if index in donor_indices:
            donor_id = donor_indices[index]
            assert donors[donor_id]['target'] == entry['target']
            entry.update(provenance='sqlite_verified_variant', db_id=donor_id, donor_source=donors[donor_id]['source'], reason='人工核对空白、全半角括号/引号或歧义候选差异；语义与上下文一致，沿用译库译文。')
        output[entry['role'], entry['source']] = entry
    records = {r['id']: r for r in json.loads((WORK / 'visible_script_records.json').read_text('utf-8'))}
    ambiguities = json.loads((WORK / 'script_ambiguous_matches.json').read_text('utf-8'))
    selected = {'269:2': 6287, '303:4': 3818, '303:5': 30270, '314:171': 6347, '2508:58': 21950, '3355:247': 7705, '3865:30': 21950}
    decisions = []
    for ambiguity in ambiguities:
        record_id = ambiguity['record']
        record = records[record_id]
        donor_id = selected[record_id]
        entry = {'role': record['role'], 'source': record['source'], 'target': donors[donor_id]['target'], 'provenance': 'sqlite_ambiguous_manually_resolved', 'db_id': donor_id, 'donor_source': donors[donor_id]['source'], 'reason': '逐项核对上下文，采用保留场所分隔空格或较准确的联合约会措辞；同义表述选取与当前段落一致的候选。'}
        key = (entry['role'], entry['source'])
        if key in output:
            assert output[key]['target'] == entry['target']
            output[key].update(provenance=entry['provenance'], reason=entry['reason'])
        else:
            output[key] = entry
        decisions.append({'record': record_id, **entry, 'rejected_candidates': [c for c in ambiguity['candidates'] if c['id'] != donor_id]})
    extra = json.loads((WORK / 'extra_missing_records.json').read_text('utf-8'))
    extra_targets = load_targets('body_extra_targets.tsv')
    assert set(extra_targets) == {i for i, r in enumerate(extra) if r['role'] in ('body', 'case@value')}
    extra_donors = {15: 22385, 16: 22925, 24: 15440, 82: 28182, 83: 31655, 85: 31674, 87: 35016, 88: 35154, 89: 35157, 90: 35158, 91: 35161, 92: 35162, 93: 35165, 97: 34698, 98: 34702, 99: 34769, 100: 34787, 102: 34793, 109: 9099, 110: 9174}
    for index, target in extra_targets.items():
        record = extra[index]
        entry = {'role': record['role'], 'source': record['source'], 'target': target, 'provenance': 'direct_supplement_current_model', 'reason': '开场/正式附属脚本新发现显示文字，译库无对应行，按相邻语境直接补译。', 'occurrences': record.get('occurrences', [record.get('record')])}
        if index in extra_donors:
            donor_id = extra_donors[index]
            translated = donors[donor_id]['target']
            if '%name%' in record['source']:
                assert translated.count('千寻') == record['source'].count('%name%')
                translated = translated.replace('千寻', '%name%')
            if index in (97, 98):
                translated = '（' + translated + '）'
            if index == 109:
                translated = '……。' + translated
            entry.update(target=translated, provenance='sqlite_fuzzy_verified', db_id=donor_id, donor_source=donors[donor_id]['source'], reason='逐项审查近似源句：助词/漏字/称呼敬称/标点差异均不改变本句意义；保留译库正文，恢复本源动态姓名或外层括号、开头停顿。')
        key = (entry['role'], entry['source'])
        if key in output:
            assert output[key]['target'] == entry['target']
        output[key] = entry
    for entry in output.values():
        assert Counter(re.findall('%[A-Za-z_]+%', entry['source'])) == Counter(re.findall('%[A-Za-z_]+%', entry['target'])), entry
        assert '�' not in entry['target']
        assert not re.search('[ぁ-ゖァ-ヺ]', entry['target']), entry
    final = list(output.values())
    save(WORK / 'script_body_supplements.json', final)
    save(WORK / 'body_ambiguity_decisions.json', decisions)
    stats = {'original_missing_body': len(bodies), 'extra_body_and_choices': len(extra_targets), 'supplements_unique': len(final), 'ambiguous_occurrences_resolved': len(decisions), 'provenance': dict(Counter((e['provenance'] for e in final))), 'roles': dict(Counter((e['role'] for e in final))), 'macro_preservation': True}
    save(WORK / 'body_translation_stats.json', stats)
    report = _ptp_config.value('text_data_abb54469bb') % (len(extra_targets), len(final))
    (WORK / 'body_translation_review.md').write_text(report, 'utf-8')
    log(f'正文补译台账完成：原455项及额外{len(extra_targets)}项正文/选项，合并{len(final)}项；7处歧义已逐条裁决。姓名宏、损坏字符、日文假名残留检查通过。尚未写入游戏，转交主构建软换行和资源回读。')
    print(json.dumps(stats, ensure_ascii=False))
if __name__ == '__main__':
    main()
