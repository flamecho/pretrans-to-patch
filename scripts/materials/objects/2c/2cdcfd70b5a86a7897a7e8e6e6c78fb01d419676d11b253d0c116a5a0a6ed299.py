import _ptp_source_config_c2377310ae as _ptp_config
import json
import re
from project import WORK, save, log

def main():
    words = {}
    for line in (WORK / 'layout_glossary_words.tsv').read_text('utf-8').splitlines():
        if line.strip():
            source, target = line.split('\t')
            words[source] = target
    records = [r for r in json.loads((WORK / 'managedui_table_records.json').read_text('utf-8')) if r['table'].endswith('.tips')]
    out = []
    missing = []
    for r in records:
        if r['column'] != 'word':
            continue
        source = r['source']
        if source not in words:
            missing.append(source)
            continue
        target = words[source]
        item = {**r, 'target': target, 'provenance': 'direct_translation', 'reason': '结合对应词条解释补译的可见辞典标题'}
        if target == r.get('target'):
            item['provenance'] = r.get('provenance', 'translation.sqlite/rengong')
        if source == 'まち':
            item['reason'] = '对应说明明确为文字烧店名，译库孤立词命中“等等”不符本行语境，改为店名“町”。'
        out.append(item)
    assert not missing, missing
    save(WORK / 'managedui_glossary_words.json', out)
    print('words', len(out), 'unique', len(words))
    targets = {}
    for line in (WORK / 'layout_glossary_explain_targets.tsv').read_text('utf-8').splitlines():
        if line.strip():
            index, target = line.split('\t')
            index = int(index)
            assert index not in targets
            targets[index] = target
    explains = json.loads((WORK / 'layout_glossary_explains.json').read_text('utf-8'))

    def resolve(index, seen=()):
        assert index not in seen
        text = targets[index]
        return resolve(int(text[1:]), seen + (index,)) if re.fullmatch('@\\d+', text) else text
    by_source = {r['source']: resolve(r['index']) for r in explains}
    for r in records:
        if r['column'] != 'explain':
            continue
        source = r['source']
        target = by_source[source]
        assert target and '�' not in target
        assert not re.search('[\\u3041-\\u3096\\u30a1-\\u30fa]', re.sub('<[^>]*>', '', target))
        out.append({**r, 'target': target, 'provenance': 'direct_translation', 'reason': '译库无对应整条解释；结合原词条及游戏设定直接补译，<br>为可供后续度量重排的软换行。'})
    assert len(out) == 966
    combined = json.loads((WORK / 'layout_glossary_combined_matches.json').read_text('utf-8'))
    combined_by_row = {(r['table'], r['row']): r for r in combined}
    proper_names = _ptp_config.value('proper_names_52a75e9b24')
    for r in out:
        donor = combined_by_row.get((r['table'], r['row']))
        if donor:
            target = donor['target_' + r['column']]
            for before, after in proper_names.items():
                target = target.replace(before, after)
            r.update(target=target, provenance='translation.sqlite/rengong_combined_glossary', db_id=donor['db_id'], reason='按【词条标题】+解释正文组合准确匹配译库，并分别取出同一条目的标题和说明；统一已确立人名。')
        else:
            for before, after in proper_names.items():
                r['target'] = r['target'].replace(before, after)
        if r['column'] == 'word' and r['source'] == 'ミキヤ':
            r.update(target='三宫', reason=r['reason'] + '；该名在剧情译库稳定称三宫，修正辞典同条的三木谷不一致。')
        if re.search('[\\u3041-\\u3096\\u30a1-\\u30fa]', r['target']):
            r['target'] = words[r['source']] if r['column'] == 'word' else by_source[r['source']]
            r['provenance'] = 'direct_correction_of_database_residual_japanese'
            r['reason'] += '；译库字段仍残留假名，使用已补译的完整中文说明修正。'
    save(WORK / 'managedui_glossary_words.json', [r for r in out if r['column'] == 'word'])
    save(WORK / 'managedui_glossary_plan.json', out)
    print('complete', len(out), 'explain_unique', len(explains))
    log(f'辞典完整台账已保存：{len(out)}处可见标题及解释，其中{len(combined)}行通过【标题】+解释组合匹配译库，余下{483 - len(combined)}行独立补译，保留各版本说明差异并统一人名。未运行游戏，后续按实际界面宽度重排软换行。')
if __name__ == '__main__':
    main()
