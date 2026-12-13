"""Resolve/review wording before the separate lossless soft-wrap stage."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from project import *
from reviewed_translations import SUPPLEMENTS, DEBUG, TEST
from opencc import OpenCC
from pypinyin import lazy_pinyin
T2S = OpenCC('t2s')
KANA = re.compile('[ぁ-ゖァ-ヺｦ-ﾟ]')

def paired_dialogues(value):
    parts = []
    depth = 0
    start = 0
    for i, char in enumerate(value):
        if char == '「':
            depth += 1
        elif char == '」':
            depth -= 1
            if depth == 0:
                parts.append(value[start:i + 1])
                start = i + 1
    return parts if depth == 0 and start == len(value) else []

def main():
    record_approval()
    exact, norm, _, _ = legacy.load_translation_index(WORK / 'translation.sqlite')
    pages = json.loads((WORK / 'display_inventory/pages.json').read_text(encoding='utf-8'))
    others = json.loads((WORK / 'display_inventory/other_literals.json').read_text(encoding='utf-8'))
    tables = json.loads((WORK / 'text_inventory/tables.json').read_text(encoding='utf-8'))
    supplements = dict(SUPPLEMENTS)
    supplements.update(_ptp_config.value('text_mapping_e1b66d7db2'))
    for s, t in {**L.TUTORIAL_TRANSLATIONS, **L.NAME_VARIANT_TRANSLATIONS}.items():
        sp, tp = (paired_dialogues(s), paired_dialogues(t))
        if len(sp) == len(tp) and len(sp) > 1:
            for a, b in zip(sp, tp):
                supplements.setdefault(a, b)
        supplements.setdefault(s, t)
    L.GLOSSARY_TERMS['我'] = '吾'
    L.GLOSSARY_INLINE_ALIASES['我'] = tuple(dict.fromkeys([*L.GLOSSARY_INLINE_ALIASES.get('我', ()), '我']))
    L.GLOSSARY_DESCRIPTIONS['我来也の強がっている際の#n一人称は「我」。#n本当は「僕」呼び。'] = '我来也逞强时会自称“吾”，#n平时则用“我”。'
    old_control_span = L.translate_dialogue_control_span
    L.translate_dialogue_control_span = lambda source: '吾' if source == '我' else old_control_span(source)
    missing, macro_review, ledger, frozen, leftovers, targeted = ([], [], [], [], [], [])
    counts = Counter()
    anchor_file = WORK / 'reviewed_macro_targets.json'
    anchors = json.loads(anchor_file.read_text(encoding='utf-8')) if anchor_file.exists() else {}

    def resolve(source, group):
        result = legacy.resolve_translation(source, exact, norm)
        if result:
            return result
        pair = legacy.resolve_translation(source + source, exact, norm)
        if pair:
            parts = paired_dialogues(pair[0])
            if len(parts) == 2 and parts[0] == parts[1]:
                return (parts[0], 'sqlite.rengong.reviewed-duplicate-branch', pair[2], pair[3])
        if source in supplements:
            return (supplements[source], 'model-direct-reviewed-supplement', '', source)
        result = legacy.resolve_translation(source, exact, norm, allow_fuzzy=legacy._group_has_protagonist_name(group))
        if result:
            return result
        if not legacy.has_japanese_script(source):
            return (source, 'equivalent-symbol-or-latin', '', source)
        return None
    for p in pages:
        variants = []
        for vi, stored in enumerate(p['variants']):
            fields = [(v['field'], v['text']) for v in stored]
            source = legacy.source_text(fields)
            group = {'variants': [fields]}
            result = resolve(source, group)
            if result is None:
                missing.append({'file': p['file'], 'group': p['group_index'], 'variant': vi, 'source': source})
                continue
            target, method, rid, matched = result
            anchor = f"{p['file']}:{stored[0]['field']:x}:{vi}"
            if anchor in anchors:
                override = anchors[anchor]
                assert override['source'] == source and override['database_target'] == target
                target, method = (override['target'], 'model-reviewed-name-anchor')
            source_tabs = re.search('\\t+$', source)
            if source_tabs and (not target.endswith(source_tabs[0])):
                target += source_tabs[0]
            counter = Counter()
            restored = legacy.restore_name_macros(target, fields, counter)
            if counter['proportional_insertions']:
                macro_review.append({'selector': anchor, 'source': source, 'database_target': target, 'unapproved_proportional_candidate': restored})
            try:
                target = legacy.restore_color_macros(restored, fields, exact, norm)
            except AssertionError as error:
                missing.append({'role': 'color-anchor-review', 'selector': anchor, 'file': p['file'], 'source': source, 'target': restored, 'error': str(error)})
                continue
            before = [token for _, s in fields for token in legacy.MACRO_RE.findall(s)]
            after = legacy.MACRO_RE.findall(target)
            assert Counter(before) == Counter(after), ('macro multiset', p['file'], source, before, after)
            assert [x for x in before if x.startswith('#Name[')] == [x for x in after if x.startswith('#Name[')]
            assert [x for x in before if x.startswith('#Color[')] == [x for x in after if x.startswith('#Color[')]
            assert '\x00' not in target and '\r' not in target and ('\n' not in target)
            variants.append({'source_fields': stored, 'source': source, 'text': target, 'method': method, 'database_id': rid, 'matched_source': matched, 'flattened_sha256': sha(target.encode('utf-8'))})
            counts[method] += 1
            if method not in ('sqlite.rengong.exact', 'sqlite.rengong.whitespace-normalized'):
                ledger.append({'file': p['file'], 'selector': anchor, 'source': source, 'target': target, 'method': method, 'database_id': rid, 'matched_source': matched})
        frozen.append({'file': p['file'], 'group_index': p['group_index'], 'kind': p['kind'], 'variants': variants, 'text_op': p['text_op'], 'array_ops': p['array_ops']})
    seen = set()
    for row in others:
        key = (row['file'], row['field'])
        if key in seen:
            continue
        seen.add(key)
        source = row['text']
        target = None
        role = None
        if row['role'] == 'nameplate':
            target = legacy.translate_nameplate(source)
            target = _ptp_config.value('text_mapping_ce04470123').get(source, target)
            target = ''.join((part if part.startswith('#') else T2S.convert(part) for part in re.split('(#[A-Za-z]+\\[[^\\]]*\\])', target)))
            role = 'nameplate'
        elif row['file'] == 'STORY_01/SCRIPT/init/0_init.DAT' and row['field'] in (415308, 415408):
            assert source == {415308: '片桐', 415408: 'かえで'}[row['field']]
            target = {415308: '片桐', 415408: '枫'}[row['field']]
            role = 'default-name-initializer'
        elif row['file'] == 'STORY_01/SCRIPT/init/0_init.DAT' and row['opcode'] == 24228 and (source in L.CHARACTER_NAMES):
            target = L.CHARACTER_NAMES[source]
            role = 'character-display-registration'
        elif row['after_story_export'] and row['arguments'] in (1, 2, 3) and re.search('(花吹雪恋絵巻|雪月花恋絵巻|甘蜜花絵巻|万花彩絵巻)', source):
            result = legacy.resolve_translation(source, exact, norm)
            target = result[0] if result else T2S.convert(L.translate_name_text(source).replace('絵巻', '绘卷').replace(_ptp_config.value('original_text_4bdcd10d8c'), _ptp_config.value('replacement_text_765e13730e')).replace('ハーレム', '后宫'))
            for a, b in [('ハッピー', '幸福结局'), ('ノーマル', '普通结局'), ('バッド', '悲剧结局'), ('エピローグ', '尾声'), ('第ニ章', '第二章')]:
                target = target.replace(a, b)
            target = target.replace(_ptp_config.value('original_text_56e25bb303'), _ptp_config.value('replacement_text_dc0a051334')).replace(_ptp_config.value('original_text_13c810b2b8'), _ptp_config.value('replacement_text_3e77b0c3cc')).replace(_ptp_config.value('original_text_ceeb82bf9c'), _ptp_config.value('replacement_text_61f64239d1'))
            target = target.replace(_ptp_config.value('original_text_8259516673'), _ptp_config.value('replacement_text_765e13730e')).translate(str.maketrans({'伝': '传', '帯': '带', '応': '应', '悩': '恼', '揺': '摇', '桜': '樱', '発': '发', '穏': '稳', '繋': '牵', '賛': '赞', '騒': '骚'}))
            role = 'chapter-save-display-caption'
        if target is None:
            leftovers.append(row)
            continue
        assert legacy.MACRO_RE.findall(target) == legacy.MACRO_RE.findall(source), ('name/caption controls', row, target)
        if KANA.search(legacy.MACRO_RE.sub('', target)):
            missing.append({'role': role, **row, 'candidate': target})
        targeted.append({**row, 'target': target, 'role': role})
        counts[role] += 1
    table_targets = []
    table_exclusions = []
    display_gbnl = {'dbDictionary.gbin', 'dbDisciplineItem01.gbin', 'dbDisciplineItem02.gbin', 'dbDisciplineData01.gbin', 'dbOptionVoice.gbin'}
    for row in tables:
        file, source = (row['file'], row['source'])
        target = None
        method = 'model-reviewed-local-translation'
        if row['kind'] == 'GSTL':
            if file == 'strNameEntry.gstr' and row['key'] in legacy.KEYBOARD_KEYS:
                table_exclusions.append({**row, 'reason': 'functional kana input alphabet; preserves the letters being entered'})
                continue
            result = legacy.resolve_translation(source, exact, norm)
            target = result[0] if result else row['legacy_target']
            if result:
                method = result[1]
            if file == 'strDebug.gstr':
                target = DEBUG.get(row['key'])
            elif file == 'strTest.gstr':
                target = TEST.get(source)
            if row.get('key') == 'IDS_NAME_KANA_ETC':
                target = '英数符'
            if file == 'strOption.gstr' and 'ＯＮ' in source and ('ＯＦＦ' in source):
                target = source.replace('ＯＮ', '开').replace('ＯＦＦ', '关')
            if target is None and (not KANA.search(source)):
                target = source
                method = 'equivalent-number-symbol-or-caption'
        elif file in display_gbnl:
            if file == 'dbDictionary.gbin' and row['column'] == 32:
                table_exclusions.append({**row, 'reason': 'yougo_* glossary unlock flag; internal identity, not visible text'})
                continue
            if file == 'dbDictionary.gbin' and row['column'] == 16:
                head = next((r for r in tables if r['file'] == file and r['row'] == row['row'] and (r.get('column') == 8)))['source']
                chinese = L.GLOSSARY_TERMS.get(head, head)
                target = '（' + ' '.join(lazy_pinyin(chinese)).capitalize() + '）'
                method = 'Chinese-heading-pronunciation'
            elif file == 'dbDictionary.gbin' and row['column'] == 24:
                target = L.GLOSSARY_DESCRIPTIONS.get(source)
            else:
                result = legacy.resolve_translation(source, exact, norm)
                target = result[0] if result else L.translate_gbin(file, row['row'], row['column'], source)
                if result:
                    method = result[1]
                if file == 'dbDictionary.gbin' and row['column'] == 8:
                    target = L.GLOSSARY_TERMS.get(source, target)
        else:
            table_exclusions.append({**row, 'reason': 'resource/export/flag/animation key or functional input character map; not a caption column'})
            continue
        if target is None:
            missing.append({'role': 'table', **row})
            continue
        assert re.findall('%[-+0-9.]*[sduf]', source) == re.findall('%[-+0-9.]*[sduf]', target), ('format placeholders', row, target)
        if KANA.search(legacy.MACRO_RE.sub('', target)):
            missing.append({'role': 'table-kana-residue', **row, 'candidate': target})
        table_targets.append({**{k: v for k, v in row.items() if k not in ('donor', 'legacy_target')}, 'target': target, 'method': method})
        counts['table_' + row['kind']] += 1
    dump('wording_review/missing.json', missing)
    dump('wording_review/name_anchors_pending.json', macro_review)
    dump('wording_review/supplement_ledger.json', ledger)
    dump('wording_review/other_targets.json', targeted)
    dump('wording_review/preserved_internal_literals.json', leftovers)
    dump('wording_review/table_targets.json', table_targets)
    dump('wording_review/preserved_table_keys.json', table_exclusions)
    path = WORK / 'wording_review/frozen_pages.jsonl'
    with path.open('w', encoding='utf-8') as handle:
        for row in frozen:
            handle.write(json.dumps(row, ensure_ascii=False) + '\n')
    state = {'counts': dict(counts), 'pages': len(frozen), 'missing': len(missing), 'name_anchors_pending': len(macro_review), 'wording_frozen': not missing and (not macro_review), 'frozen_pages_sha256': sha(path.read_bytes()), 'runtime_tested': False}
    dump('wording_review/state.json', state)
    progress(f'译文/界面候选已整理：{len(frozen)}组、{len(table_targets)}个表显示值；待补译项{len(missing)}、姓名锚点待核{len(macro_review)}。尚未开始软换行回写。')
    print(json.dumps(state, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
