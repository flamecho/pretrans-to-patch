"""Native PC Unity data replacement from exact source and reviewed display plans."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e88f288efb as _ptp_config
from project_common import *
from collections import Counter, defaultdict
from copy import deepcopy
import re
import sys
import UnityPy
from UnityPy.helpers.TypeTreeNode import TypeTreeNode
from build_fonts import apply_fonts
from supplementary_translations import build_lexicon
from manual_supplementary import add_manual
import condition_translations
import textasset_translations
STAGE = ROOT / 'build/candidate-v2/The_Hand_of_the_Crownbearer_Data'
NODES = load(ANALYSIS / 'component-nodes.json')
UTAGE_NODES = load(EXTRACTION / 'scripts/_lib/utage_crown_nodes.json')
INDEX_CACHE = {}

def normalize_text_length(grid):
    grid['textLength'] = sum((len(s.encode('utf-16-le')) // 2 for r in grid['rows'] for s in r['strings']))

def set_grid_cell(grid, row_index, column, expected, target):
    header = grid['rows'][grid.get('headerRow', 0)]['strings']
    index = header.index(column)
    if id(grid) not in INDEX_CACHE:
        INDEX_CACHE[id(grid)] = ({r['rowIndex']: r for r in grid['rows']}, dict(zip(grid.get('entityIndexTbl', []), grid.get('entityDataList', []))))
    rows, entities = INDEX_CACHE[id(grid)]
    row = rows[row_index]
    entity = entities.get(row_index)
    cached_target = target
    if row['strings'][index] != expected:
        assert entity and entity['originalStrings'][index] == expected
        old_macros = re.findall('<param=[^>]+>', expected)
        cached_macros = re.findall('<param=[^>]+>', row['strings'][index])
        assert len(old_macros) == len(cached_macros)
        assert re.sub('<param=[^>]+>', '@', expected) == re.sub('<param=[^>]+>', '@', row['strings'][index])
        mapping = dict(zip(old_macros, cached_macros))
        cached_target = re.sub('<param=[^>]+>', lambda m: mapping.get(m[0], m[0]), target)
    row['strings'][index] = cached_target
    if entity:
        assert entity['originalStrings'][index] == expected
        entity['originalStrings'][index] = target

def patch_utage(objects):
    wanted = {pid: deepcopy(load(ANALYSIS / f'utage/object_{pid}.json')) for pid in (795, 796, 797)}
    chapter, book = (wanted[795], wanted[796])
    grids = {g['name'].split(':')[-1]: g for g in book['importGridList']}
    edits = []
    for row in load(ANALYSIS / 'story-cells.layout.json'):
        sheet, rid = row['selector'].split(':')
        rid = int(rid)
        set_grid_cell(grids[sheet], rid, 'Text', row['source'], row['target'])
        edits.append({'object': 796, 'sheet': sheet, 'row': rid, 'column': 'Text', 'source': row['source'], 'target': row['target']})
    aliases = load(ANALYSIS / 'display-localization-aliases.json')
    for sheet, grid in grids.items():
        header = grid['rows'][0]['strings']
        for row in grid['rows'][1:]:
            if row['isEmpty'] or row['isCommentOut']:
                continue
            cmd = row['strings'][0] if row['strings'] else ''
            if cmd == 'SendMessage':
                for column in ('Arg3', 'Arg4'):
                    idx = header.index(column)
                    old = row['strings'][idx]
                    target = aliases.get(old, _ptp_config.value('text_mapping_0463bd0f9e').get(old))
                    assert target is not None, old
                    set_grid_cell(grid, row['rowIndex'], column, old, target)
                    edits.append({'object': 796, 'sheet': sheet, 'row': row['rowIndex'], 'column': column, 'source': old, 'target': target})
            for column, old in list(zip(header, row['strings'])):
                if cmd not in ('If', 'ElseIf', 'Jump') or column not in ('Arg1', 'Arg2'):
                    continue

                def alias_comparison(m):
                    var, jp = (m[1], m[2])
                    zh = aliases.get(jp)
                    if not zh:
                        return m[0]
                    return '(' + m[0] + '||' + var + '=="' + zh + '")'
                target = re.sub('\\b(tempString|name|PlayerName)=="([^"\\r\\n]+)"', alias_comparison, old)
                if target != old:
                    set_grid_cell(grid, row['rowIndex'], column, old, target)
                    edits.append({'object': 796, 'sheet': sheet, 'row': row['rowIndex'], 'column': column, 'source': old, 'target': target, 'purpose': 'Accept Chinese answers alongside original Japanese; same branch target'})
    settings = {g['name'].split(':')[-1]: g for g in chapter['settingList']}
    skipped = []
    for row in load(ANALYSIS / 'supplementary-cells.prepared.json'):
        if row['sheet'] == 'NameTbl{}' and row['column'] == 'chara' or (row['sheet'] == 'CharaTbl{}' and row['column'] == 'name'):
            skipped.append({'sheet': row['sheet'], 'row': row['row'], 'column': row['column'], 'source': row['source'], 'chinese_display': row['target_wording'], 'reason': 'Internal identity preserved; localized at display consumer'})
            continue
        if row['source'] == row['target_wording']:
            continue
        grid = settings[row['sheet']]
        set_grid_cell(grid, row['row'], row['column'], row['source'], row['target_wording'])
        edits.append({'object': 795, **{k: row[k] for k in ('sheet', 'row', 'column', 'source')}, 'target': row['target_wording']})
    param_values = {'PlayerSystemName': '雷哈特', 'PlayerSystemME': '我', 'PlayerName': '雷哈特', 'PlayerName_1': '雷', 'PlayerName_2': '哈', 'PlayerName_3': '特', 'ME': '我', 'NickName': '一无是处的乡下人'}
    for row in settings['Param']['rows'][1:]:
        if row['strings'] and row['strings'][0] in param_values:
            key = row['strings'][0]
            target = param_values[key]
            original = row['strings'][2]
            set_grid_cell(settings['Param'], row['rowIndex'], 'Value', original, target)
            edits.append({'object': 795, 'sheet': 'Param', 'row': row['rowIndex'], 'column': 'Value', 'source': original, 'target': target})
    localize = settings['Localize']
    existing = {r['strings'][0] for r in localize['rows'] if r['strings']}
    extra = []
    rid = max((r['rowIndex'] for r in localize['rows'])) + 1
    for source, target in aliases.items():
        if source in existing:
            continue
        row = {'rowIndex': rid, 'strings': [source, target], 'isEmpty': 0, 'isCommentOut': 0}
        localize['rows'].append(row)
        extra.append(row)
        existing.add(source)
        rid += 1
    for g in chapter['settingList'] + book['importGridList']:
        normalize_text_length(g)
    for pid in (795, 796):
        node = TypeTreeNode.from_list(UTAGE_NODES[str(pid)])
        objects[pid].save_typetree(wanted[pid], nodes=node)
    write(ANALYSIS / 'utage-cell-edits.json', edits)
    write(ANALYSIS / 'utage-localization-alias-rows.json', extra)
    write(ANALYSIS / 'internal-identities-preserved.json', skipped)
    write(ANALYSIS / 'utage-wanted-795.json', wanted[795])
    write(ANALYSIS / 'utage-wanted-796.json', wanted[796])
    print('UTAGE', len(edits), 'edited cells,', len(extra), 'additional localization aliases', flush=True)
    return {795, 796}

def patch_textassets(objects):
    lexicon = add_manual(build_lexicon())
    changed = set()
    audit = []
    for pid in (305, 306, 307, 308):
        obj = objects[pid].read()
        source = obj.m_Script
        lines = source.splitlines(keepends=True)
        targets = []
        for line in lines:
            end = '\r\n' if line.endswith('\r\n') else '\n' if line.endswith('\n') else ''
            cells = line.rstrip('\r\n').split('\t')
            if len(cells) > 1 and cells[0].lstrip('\ufeff') != 'Key' and cells[1]:
                old = cells[1]
                new = lexicon.get(old, lexicon.get(old.replace('\\n', '\n')))
                if new is None and (not re.search('[ぁ-ゖァ-ヺ一-鿿]', old)):
                    new = old
                assert new is not None, ('Untranslated TextAsset', pid, repr(old))
                assert sorted(re.findall('\\{\\d+\\}', old)) == sorted(re.findall('\\{\\d+\\}', new))
                if '\\n' in old:
                    new = new.replace('\n', '\\n')
                cells[1] = new
                audit.append({'path_id': pid, 'key': cells[0], 'source': old, 'target': new})
            targets.append('\t'.join(cells) + end)
        obj.m_Script = ''.join(targets)
        obj.save()
        changed.add(pid)
    write(ANALYSIS / 'textasset-message-edits.json', audit)
    return changed

def patch_ui(filename, objects):
    ui = [r for r in load(ANALYSIS / 'ui-cells.prepared.json') if r['asset'] == filename]
    components = {r['path_id']: r for r in load(ANALYSIS / f'components/{filename}.mono.json')}
    changed = set()
    wanted = []
    for edit in ui:
        pid = edit['path_id']
        item = components[pid]
        node = TypeTreeNode.from_list(NODES[item['class']])
        tree = objects[pid].read_typetree(nodes=node, check_read=True)
        assert decode(tree[edit['field']]) == edit['source']
        tree[edit['field']] = list(edit['target_wording'].encode('utf8')) if isinstance(tree[edit['field']], list) else edit['target_wording']
        objects[pid].save_typetree(tree, nodes=node)
        changed.add(pid)
        wanted.append({'path_id': pid, 'class': item['class'], 'field': edit['field'], 'target': edit['target_wording']})
    write(ANALYSIS / f'ui-wanted-{filename}.json', wanted)
    return changed

def main():
    assert load(ANALYSIS / 'font-approval.json')['approved']
    assert not load(ANALYSIS / 'story-cells.pending.json')
    assert not load(ANALYSIS / 'supplementary-cells.pending.json')
    assert not load(ANALYSIS / 'ui-cells.pending.json')
    assert not load(ANALYSIS / 'layout-errors.json')
    STAGE.mkdir(parents=True, exist_ok=True)
    manifests = []
    font_reports = []
    for filename in ('sharedassets0.assets', 'resources.assets', 'level0'):
        target = STAGE / filename
        assert not target.exists(), 'Keep prior resource candidate'
        env = UnityPy.load(str(DATA / filename))
        asset = next(iter(env.assets))
        objects = {o.path_id: o for o in env.objects}
        originals = {pid: sha(o.get_raw_data()) for pid, o in objects.items()}
        changed = set()
        if filename == 'sharedassets0.assets':
            changed |= patch_utage(objects)
            changed |= patch_textassets(objects)
        changed |= patch_ui(filename, objects)
        font_changed, font_report = apply_fonts(filename, objects)
        changed |= font_changed
        font_reports.extend(({'asset': filename, **r} for r in font_report))
        data = asset.save()
        target.write_bytes(data)
        reopened = UnityPy.load(str(target))
        actual = {o.path_id: o for o in reopened.objects}
        assert set(actual) == set(objects)
        different = {pid for pid, obj in actual.items() if sha(obj.get_raw_data()) != originals[pid]}
        assert different <= changed, (filename, 'unintended objects', different - changed)
        ui_targets = load(ANALYSIS / f'ui-wanted-{filename}.json')
        for item in ui_targets:
            tree = actual[item['path_id']].read_typetree(nodes=TypeTreeNode.from_list(NODES[item['class']]), check_read=True)
            assert decode(tree[item['field']]) == item['target']
        if filename == 'sharedassets0.assets':
            for pid in (795, 796):
                tree = actual[pid].read_typetree(nodes=TypeTreeNode.from_list(UTAGE_NODES[str(pid)]), check_read=True)
                assert tree == load(ANALYSIS / f'utage-wanted-{pid}.json')
        for r in font_report:
            from build_fonts import FONT_NODE
            tree = actual[r['font_path_id']].read_typetree(nodes=FONT_NODE, check_read=True)
            texture = actual[r['texture_path_id']].read()
            assert sha(texture.image.getchannel('A').tobytes()) == r['atlas_decoded_alpha_sha256']
            assert len(tree['m_CharacterTable']) == r['characters']
        manifests.append({'path': filename, 'source_sha256': sha(DATA / filename), 'target_sha256': sha(target), 'source_bytes': (DATA / filename).stat().st_size, 'target_bytes': target.stat().st_size, 'object_count': len(objects), 'changed_objects': sorted(different), 'unchanged_object_count': len(objects) - len(different), 'all_non_target_objects_byte_identical': True})
        print('SAVED & REOPENED', filename, len(data), 'bytes', len(different), 'changed objects', flush=True)
        progress('资源构建进度', [f'{filename}已写入隔离候选并严格重开；{len(different)}个目标对象变化，其他{len(objects) - len(different)}个对象逐字节哈希一致。', '原文件未覆盖，未启动游戏；继续其他资源和独立验证。'])
    write(ANALYSIS / 'resource-build-manifest.json', manifests)
    write(ANALYSIS / 'font-build-report.json', font_reports)
    print('Resource build complete; runtime_tested:false')
if __name__ == '__main__':
    main()
