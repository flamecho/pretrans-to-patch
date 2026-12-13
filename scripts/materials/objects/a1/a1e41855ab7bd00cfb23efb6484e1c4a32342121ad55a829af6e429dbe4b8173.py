"""Inventory and freeze exact UI selectors; query supplied donor before supplements."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_f19fb60a64 as _ptp_config
import collections
import json
import re
import sqlite3
from patch_codecs import bin_strings, members, parse, sarc, unpack, walk
from project_io import WORK, progress, save_json
from translation_data import GLOSSARY, LOCALIZE, PLACEHOLDER_LAYOUTS, TITLE_TERMS, UI
DISPLAY_SUBSTITUTIONS = _ptp_config.value('display_substitutions_f6fa32245b')
NORMALIZE = {'lua/charasel.lua': {'main.8': [(7, 6, 5)], 'main.14.0': [(65, 4, 5)]}, 'lua/sp_event.lua': {'main.12': [(20, 5, 5)]}, 'lua/saveload.lua': {'main.3': [(47, 10, None), (33, 8, None)]}}

def title_text(value):
    target = value
    for a, b in sorted(TITLE_TERMS.items(), key=lambda x: -len(x[0])):
        target = target.replace(a, b)
    target = re.sub('(\\d+)話', '\\1话', target)
    return target

def main():
    root = WORK / 'analysis/display_inventory'
    translations, excluded = ([], [])

    def add(kind, source, target, **selector):
        assert '�' not in target and (not re.search('[ぁ-ゖァ-ヺ]', target)), (source, target)
        assert collections.Counter(re.findall('#s\\d+|%[sd]', source)) == collections.Counter(re.findall('#s\\d+|%[sd]', target))
        translations.append({'kind': kind, **selector, 'source': source, 'target': target})
    for item in json.loads((root / 'layouts.json').read_text(encoding='utf-8')):
        for p in item['text_panes']:
            source = p['text']
            if not source:
                continue
            context = {k: item[k] for k in ('archive', 'member', 'nested')}
            context.update(pane=p['name'], section_offset=p['section_offset'])
            if '.enUS.' in item['archive'] or item['archive'].startswith('debug.') or p['name'] == 'debug':
                excluded.append({**context, 'source': source, 'reason': 'English language or development-only surface'})
                continue
            if source in UI:
                add('layout', source, UI[source], **context)
            elif item['nested'] in PLACEHOLDER_LAYOUTS or (item['archive'] == 'sp_event.nxonnx32.jaJP.bea' and p['name'] == 'text'):
                excluded.append({**context, 'source': source, 'reason': 'runtime-overwritten display buffer; capacity and original geometry preserved'})
            elif source.strip():
                raise ValueError(f'Unclassified layout text: {context!r} {source!r}')
    for item in json.loads((root / 'tables.json').read_text(encoding='utf-8')):
        name = item['member']
        if name == 'static/localize.bin':
            ss = item['strings']
            assert len(ss) == 1348 and ss[0] == 'sss'
            seen = set()
            for i in range(449):
                key, source = (ss[i + 1], ss[i + 450])
                if source:
                    assert key in LOCALIZE, (key, source)
                    add('table', source, LOCALIZE[key], archive=item['archive'], member=name, string_index=i + 450, key=key)
                    seen.add(key)
            assert seen == LOCALIZE.keys()
        elif name in ('static/script.bin', 'static/unlock.bin') and '.enUS.' not in item['archive']:
            for i, source in enumerate(item['strings']):
                if any((ord(c) > 127 for c in source)):
                    target = title_text(source)
                    assert target != source
                    add('table', source, target, archive=item['archive'], member=name, string_index=i)
        elif name == 'static/bgm.bin':
            excluded.append({'archive': item['archive'], 'member': name, 'reason': "CP932 table belongs to DIABOLIK LOVERS; no SpecialSound menu/consumer reachable in this title's sp_menu Lua; retain unused foreign-title data"})
    for item in json.loads((root / 'lua.json').read_text(encoding='utf-8')):
        for p in item['protos']:
            for i, source in enumerate(p['consts']):
                if isinstance(source, str) and any(('\u3040' <= c <= 'ヿ' or '一' <= c <= '鿿' for c in source)):
                    assert source in UI, (item['member'], p['path'], source)
                    add('lua', source, UI[source], archive=item['archive'], member=item['member'], proto=p['path'], constant_index=i)
    con = sqlite3.connect(next((WORK / 'original/donor').glob('*.sqlite')).as_uri() + '?mode=ro', uri=True)
    exact, normalized = (collections.defaultdict(list), collections.defaultdict(list))
    norm = lambda s: re.sub('[\\u3000 \\r\\n\\t]', '', s)
    for i, source, value in con.execute('select id,source,machineTrans from artificialtrans'):
        candidate = {'id': i, 'source': source, 'target': json.loads(value).get('rengong')}
        exact[source].append(candidate)
        normalized[norm(source)].append(candidate)
    con.close()
    for row in translations:
        candidates = exact[row['source']] or normalized[norm(row['source'])]
        row['donor_candidates'] = candidates
        if candidates:
            assert row['source'] in ('はい', 'いいえ'), row
            row['provenance'] = 'model-authored UI button form; donor dialogue 是的/不是 considered, unsuitable for menu context'
        else:
            row['provenance'] = 'model-authored supplement; no exact or whitespace-normalized supplied-database match'
    result = {'translations': translations, 'excluded': excluded, 'display_only_normalization': NORMALIZE, 'display_substitutions': DISPLAY_SUBSTITUTIONS, 'image_text_excluded': True, 'source_tables_unchanged': ['static/chara.bin', 'static/bg.bin', 'static/bgm.bin', 'static/chapter.bin', 'static/openinfo.bin', 'static/storylist.bin'], 'runtime_tested': False}
    save_json(WORK / 'analysis/ui_plan/plan.json', result)
    progress(f'界面译文冻结：{len(translations)}个精确文本位置；菜单/弹窗/默认姓名/章节及解锁标签已列入，{len(excluded)}处英语/开发用/动态占位/非本作数据保留并说明原因。')
    print(dict(collections.Counter((r['kind'] for r in translations))))
if __name__ == '__main__':
    main()
