"""FD table display selectors, not broad Japanese-literal replacement."""
from __future__ import annotations
import collections
import hashlib
import json
import re
from project import ROOT, load, save, log
from plan_layout import Wrapper

def main():
    records = [json.loads(line) for line in (ROOT / 'translation/frozen_records.jsonl').read_text(encoding='utf-8').splitlines()]
    methods = {int(method['token'], 16): method for method in load(ROOT / 'extract/managed_methods.json')}
    wrapper = Wrapper(records)
    plan, pending, phrase_cuts = ([], [], [])

    def add(site, source, target, record, field, width, maxrows, size):
        header = methods[int(site['method_token'], 16) if isinstance(site['method_token'], str) else site['method_token']]['il'][0]['offset']
        token = int(site['method_token'], 16) if isinstance(site['method_token'], str) else site['method_token']
        assert header in (1, 12)
        lines, cuts = wrapper.wrap(target, width, maxrows, size, optional=False)
        if lines is None:
            pending.append({'record': record['record'], 'field': field, 'source': source, 'target': target, 'width': width, 'rows': maxrows, 'size': size})
            return
        row = {'method_token': token, 'il_offset': site['il_offset'] - header, 'source': source, 'target': '<br>'.join(lines), 'source_op': 'ldstr', 'owner': site['owner'], 'record': record['record'], 'field': field, 'frozen_target': target, 'frozen_sha256': hashlib.sha256(target.encode('utf-8')).hexdigest(), 'layout': {'width': width, 'maxrows': maxrows, 'size': size, 'lines': lines, 'measured_widths': [wrapper.width(line, size) for line in lines]}, 'provenance': record['provenance']}
        assert row['target'].replace('<br>', '') == target
        plan.append(row)
        for cut in cuts:
            phrase_cuts.append({'record': record['record'], 'field': field, 'target': target, **cut})
    for record in records:
        if record['kind'] == 'managed:dictionary':
            match = re.match('^【([^】]+)】(.*)$', record['target'], re.S)
            add(record['word']['site'], record['word']['value'], match[1], record, 'word', 380, 1, 16)
            add(record['explain']['site'], record['explain']['value'], match[2], record, 'explain', 350, 10, 13)
        elif record['kind'].startswith('managed:'):
            if record['owner'].endswith('.special_subscenario_item'):
                field = record['kind'].split(':')[1]
                config = (476, 1, 12) if field == 'title' else (476, 2, 12)
            elif record['owner'].startswith('Sqt.AF.'):
                field = record['kind'].split(':')[1]
                config = (610, 2, 12)
            else:
                field = record['kind'].split(':')[1]
                config = (476, 2, 12)
            add(record['site'], record['source'], record['target'], record, field, *config)
    native = load(ROOT / 'translation/native_message_plan.json')
    for row in native:
        plan.append({**row, 'layout': {'retained_reviewed_native_message_breaks': True}})
    selectors = [(row['method_token'], row['il_offset']) for row in plan]
    assert len(selectors) == len(set(selectors))
    tables = load(ROOT / 'extract/managed_tables.json')
    history_keys = set()
    for table in tables:
        if table['owner'].startswith(('Sqt.ALL.', 'Sqt.BV.', 'Sqt.FG.', 'Sqt.PR.')) and table['owner'].endswith('.history'):
            for row in table['rows']:
                history_keys.add(row['name']['value'])
    aliases = {}
    for row in records:
        if row['kind'] == 'nameplate' and row['source'] in history_keys and (row['source'] != row['target']):
            if '%' in row['source'] or row['source'] in ('その他', '__heroine__', '__monologue__', '__sceneback__'):
                continue
            if row['target'] in aliases:
                assert aliases[row['target']] == row['source'], row
            aliases[row['target']] = row['source']
    save(ROOT / 'build/managed_patch_plan.json', plan)
    save(ROOT / 'build/managed_layout_pending.json', pending)
    save(ROOT / 'build/managed_phrase_cuts.json', phrase_cuts)
    save(ROOT / 'build/history_alias_map.json', aliases)
    save(ROOT / 'build/history_key_evidence.json', {'keys': sorted(history_keys), 'translated_aliases': aliases, 'tables_not_modified': True, 'lookup_only_helper': 'Scenes.HistoryScene.SetHistoryParts'})
    print('managed fields', len(plan), 'pending', len(pending), 'phrase cuts', len(phrase_cuts), 'history aliases', len(aliases))
    for row in pending[:30]:
        print(row)
    log(f'托管文字补丁已规划{len(plan)}处精准指令选择器，界面排版待处理{len(pending)}项；{len(aliases)}个中文名札仅在历史头像查找时映回原内部键。')
if __name__ == '__main__':
    main()
