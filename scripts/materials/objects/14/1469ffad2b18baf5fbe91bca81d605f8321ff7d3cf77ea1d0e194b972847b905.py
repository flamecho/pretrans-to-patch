"""Apply exactly FF1D->00B7 to inventoried translated display fields in v3."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_d8ac133a9e as _ptp_config
from project_common import *
from collections import Counter
from copy import deepcopy
import shutil
import subprocess
import UnityPy
from UnityPy.helpers.TypeTreeNode import TypeTreeNode
BASE = ROOT / 'build/candidate-v10-default-name-fix/The_Hand_of_the_Crownbearer_Data'
STAGE = ROOT / 'build/candidate-v12-name-separator/The_Hand_of_the_Crownbearer_Data'
REVISION = ANALYSIS / 'revision-name-separator-20261207'
FILES = ['sharedassets0.assets', 'resources.assets', 'level0', 'Managed/Utage.dll', 'Managed/Assembly-CSharp.dll']
UTAGE = load(EXTRACTION / 'scripts/_lib/utage_crown_nodes.json')
COMPONENTS = load(ANALYSIS / 'component-nodes.json')

def value_at(tree, path):
    for key in path:
        tree = tree[key]
    return tree

def set_at(tree, path, value):
    parent = value_at(tree, path[:-1])
    parent[path[-1]] = value

def edit(tree, path, records, selector):
    old = value_at(tree, path)
    encoded = isinstance(old, list)
    text = decode(old)
    if '＝' not in text:
        return
    new_text = text.replace('＝', '·')
    new = list(new_text.encode('utf-8')) if encoded else new_text
    assert len(text.encode('utf-16-le')) == len(new_text.encode('utf-16-le'))
    assert text.splitlines(keepends=True) == new_text.replace('·', '＝').splitlines(keepends=True) or text.replace('＝', '·') == new_text
    set_at(tree, path, new)
    records.append({'path': path, 'before': old, 'after': new, 'selector': selector, 'symbols': text.count('＝')})

def grid_cell(tree, list_name, sheet, rid, column, records):
    gi = next((i for i, grid in enumerate(tree[list_name]) if grid['name'].split(':')[-1] == sheet))
    grid = tree[list_name][gi]
    ci = grid['rows'][grid.get('headerRow', 0)]['strings'].index(column)
    ri = next((i for i, row in enumerate(grid['rows']) if row['rowIndex'] == rid))
    selector = f'{sheet}:{rid}:{column}'
    edit(tree, [list_name, gi, 'rows', ri, 'strings', ci], records, selector)
    if rid in grid.get('entityIndexTbl', []):
        ei = grid['entityIndexTbl'].index(rid)
        edit(tree, [list_name, gi, 'entityDataList', ei, 'originalStrings', ci], records, selector + ':template')

def main():
    assert not STAGE.exists()
    REVISION.mkdir(exist_ok=True)
    previous = load(ANALYSIS / 'regression-name-menu-20261207/release-artifact.v10.json')
    assert sha(previous['path']) == previous['sha256']
    frozen = load(ANALYSIS / 'release-freeze.json')
    assert all((sha(ANALYSIS / name) == digest for name, digest in frozen['analysis_sha256'].items()))
    story = [row for row in load(ANALYSIS / 'story-cells.layout.json') if '＝' in row['target']]
    supplementary = [row for row in load(ANALYSIS / 'supplementary-cells.prepared.json') if '＝' in row['target_wording']]
    ui = [row for row in load(ANALYSIS / 'ui-cells.prepared.json') if '＝' in row['target_wording']]
    assert (len(story), len(supplementary), len(ui)) == (61, 12, 2)
    changes = []
    for filename in ('sharedassets0.assets', 'resources.assets', 'level0'):
        target = STAGE / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        if filename == 'resources.assets':
            shutil.copy2(BASE / filename, target)
            continue
        env = UnityPy.load(str(BASE / filename))
        objects = {obj.path_id: obj for obj in env.objects}
        asset = next(iter(env.assets))
        plans = {}
        if filename == 'sharedassets0.assets':
            for pid in (795, 796):
                node = UTAGE[str(pid)]
                tree = objects[pid].read_typetree(nodes=TypeTreeNode.from_list(node), check_read=True)
                plans[pid] = {'tree': tree, 'nodes': node, 'edits': []}
            for row in story:
                sheet, rid = row['selector'].split(':')
                grid_cell(plans[796]['tree'], 'importGridList', sheet, int(rid), 'Text', plans[796]['edits'])
            for row in supplementary:
                grid_cell(plans[795]['tree'], 'settingList', row['sheet'], row['row'], row['column'], plans[795]['edits'])
            tree = plans[795]['tree']
            gi = next((i for i, g in enumerate(tree['settingList']) if g['name'].endswith(':Localize')))
            for ri, row in enumerate(tree['settingList'][gi]['rows'][1:], 1):
                if len(row['strings']) > 1:
                    edit(tree, ['settingList', gi, 'rows', ri, 'strings', 1], plans[795]['edits'], f"Localize:{row['rowIndex']}:display")
        else:
            for row in ui:
                assert row['asset'] == filename
                pid = row['path_id']
                node = COMPONENTS[row['class']]
                tree = objects[pid].read_typetree(nodes=TypeTreeNode.from_list(node), check_read=True)
                plans[pid] = {'tree': tree, 'nodes': node, 'edits': []}
                assert decode(tree[row['field']]) == row['target_wording']
                edit(tree, [row['field']], plans[pid]['edits'], f"UI:{pid}:{row['field']}")
        for pid, plan in plans.items():
            assert plan['edits']
            objects[pid].save_typetree(plan['tree'], nodes=TypeTreeNode.from_list(plan['nodes']))
            changes.append({'asset': filename, 'path_id': pid, 'nodes': plan['nodes'], 'edits': plan['edits']})
        target.write_bytes(asset.save())
        print('SAVED', filename, 'target objects', sorted(plans), flush=True)
    managed = STAGE / 'Managed'
    managed.mkdir()
    shutil.copy2(BASE / 'Managed/Assembly-CSharp.dll', managed / 'Assembly-CSharp.dll')
    helpers = ROOT / 'dependencies/mono-cecil-0.11.6/lib/net40'
    compiler = Path(_ptp_config.value('input_ca0e9d05ff'))
    helper = helpers / 'PatchNameSeparatorV11.exe'
    subprocess.run([str(compiler), '/nologo', '/target:exe', f'/out:{helper}', f"/reference:{helpers / 'Mono.Cecil.dll'}", '/reference:System.Web.Extensions.dll', str(ROOT / 'PatchNameSeparator.cs')], check=True)
    subprocess.run([str(helper), 'build', str(BASE / 'Managed/Utage.dll'), str(managed / 'Utage.dll')], check=True)
    config = load(ANALYSIS / 'managed-transform-config.v7.json')
    config['aliases'] = {key: value.replace('＝', '·') for key, value in config['aliases'].items()}
    config['output'] = str(managed)
    write(REVISION / 'managed-transform-config.v11.json', config)
    write(REVISION / 'resource-edits.v11.json', changes)
    prepared = {}
    for filename, field in [('story-cells.layout.json', 'target'), ('supplementary-cells.prepared.json', 'target_wording'), ('ui-cells.prepared.json', 'target_wording')]:
        values = load(ANALYSIS / filename)
        for row in values:
            row[field] = row[field].replace('＝', '·')
        write(REVISION / filename, values)
        prepared[filename] = sha(REVISION / filename)
    report = {'baseline': str(BASE), 'stage': str(STAGE), 'runtime_tested': False, 'requested_character': '·', 'requested_codepoint': 'U+00B7', 'logical_display_rows': {'story': 61, 'supplementary': 12, 'ui': 2}, 'logical_separators_replaced': 103, 'resource_fields_including_templates_and_localization_mirrors': sum((len(p['edits']) for p in changes)), 'revised_display_ledgers_sha256': prepared, 'files': [{'path': filename, 'before': sha(BASE / filename), 'after': sha(STAGE / filename)} for filename in FILES]}
    write(REVISION / 'candidate-v11.json', report)
    progress('姓名连接符候选已生成', ['61条正文、12条辅助表、2处界面中的103个姓名全角等号已改为用户指定的·，同步显示本地化镜像与程序映射值。', '日文原始键、动态姓名宏、表达式、选项跳转与所有换行保留；五份已批准字体均已有·且占宽不大于＝，无需改字库。', '保留v3及旧冻结台账，以新修订台账继续独立回读核验。'])
if __name__ == '__main__':
    main()
