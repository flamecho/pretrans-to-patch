"""Translate individually identified AF visible columns; keep file/flag keys intact."""
import _ptp_source_config_c2377310ae as _ptp_config
import json
import re
import sqlite3
from collections import Counter
from project import WORK, save, log
NAMES = _ptp_config.value('names_d87f5a1ac5')
EXPLICIT = _ptp_config.value('explicit_78cda54eb3')

def direct(source):
    if source in EXPLICIT:
        return EXPLICIT[source]
    patterns = [('と真相に辿り着くとオープンします。', '与{}一同揭开真相后开放。'), ('の設定資料です。', '{}的设定资料。'), ('と結ばれるとオープンします。', '与{}结为恋人后开放。'), ('とのフェアリーテイルです。', '与{}共谱的童话。'), ('との和を感じる物語です。', '与{}共同演绎的和风故事。'), ('視点のその後の物語です。', '以{}的视角描写的后日谈。'), ('とのその後の物語です。', '与{}的后日谈。')]
    for suffix, template in patterns:
        if source.endswith(suffix):
            name = source[:-len(suffix)]
            if name in NAMES:
                return template.format(NAMES[name])
    raise KeyError(source)

def main():
    sources = json.loads((WORK / 'body_af_sources.json').read_text('utf-8'))
    assert len(sources) == 141
    with sqlite3.connect(WORK / 'translation.sqlite') as connection:
        donors = {source: (i, json.loads(target)['rengong']) for i, source, target in connection.execute('SELECT id, source, machineTrans FROM artificialtrans')}
    plan = []
    for item in sources:
        source = item['value']
        if source in donors:
            donor_id, target = donors[source]
            provenance = f'sqlite_exact_verified:{donor_id}'
        else:
            target = direct(source)
            provenance = 'direct_supplement_current_model:AF_visible_column'
        assert target.strip() and '�' not in target
        assert not re.search('[ぁ-ゖァ-ヺ]', target), target
        assert source.count('<br>') == target.count('<br>')
        assert item['method_token'] and item['il_offset'] is not None
        plan.append({'assembly': 'Assembly-CSharp.dll', 'method_token': item['method_token'], 'il_offset': item['il_offset'], 'source': source, 'target': target, 'table': item['table'], 'column': item['column'], 'row': item['row'], 'provenance': provenance})
    assert len({(q['method_token'], q['il_offset']) for q in plan}) == 141
    save(WORK / 'managedui_af_plan.json', plan)
    save(WORK / 'body_af_stats.json', {'entries': len(plan), 'unique_source': len({q['source'] for q in plan}), 'tables': dict(Counter((q['table'] for q in plan))), 'scope': ['title', 'explanation_unopened', 'explantion_opened'], 'keys_modified': False, 'runtime_tested': False})
    log(_ptp_config.value('text_data_ee6200c93c'))
if __name__ == '__main__':
    main()
