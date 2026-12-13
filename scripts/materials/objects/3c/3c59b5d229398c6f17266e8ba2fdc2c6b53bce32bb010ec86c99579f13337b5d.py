"""Preserve v2; revise only final page-reviewed cells and managed helpers in v3."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project_common import *
from build_resources import set_grid_cell, normalize_text_length, UTAGE_NODES
from UnityPy.helpers.TypeTreeNode import TypeTreeNode
import UnityPy
import shutil

def main():
    previous = ROOT / 'build/candidate-v2/The_Hand_of_the_Crownbearer_Data'
    stage = ROOT / 'build/candidate-v3/The_Hand_of_the_Crownbearer_Data'
    stage.mkdir(parents=True, exist_ok=True)
    changes = load(ANALYSIS / 'layout-page-review.json')['changed_fields']
    assert not load(ANALYSIS / 'layout-page-review.json')['issues']
    targets = {r['selector']: r['target'] for r in load(ANALYSIS / 'story-cells.layout.json')}
    source_manifest = load(ANALYSIS / 'resource-build-manifest.json')
    result = []
    edits = load(ANALYSIS / 'utage-cell-edits.json')
    for filename in ('sharedassets0.assets', 'resources.assets', 'level0'):
        output = stage / filename
        assert not output.exists(), output
        if filename == 'sharedassets0.assets':
            env = UnityPy.load(str(previous / filename))
            asset = next(iter(env.assets))
            objects = {o.path_id: o for o in env.objects}
            node = TypeTreeNode.from_list(UTAGE_NODES['796'])
            tree = objects[796].read_typetree(nodes=node, check_read=True)
            grids = {g['name'].split(':')[-1]: g for g in tree['importGridList']}
            before = {pid: sha(o.get_raw_data()) for pid, o in objects.items()}
            for change in changes:
                sheet, rid = change['selector'].split(':')
                set_grid_cell(grids[sheet], int(rid), 'Text', change['before'], change['after'])
            for g in grids.values():
                normalize_text_length(g)
            objects[796].save_typetree(tree, nodes=node)
            output.write_bytes(asset.save())
            actual = {o.path_id: o for o in UnityPy.load(str(output)).objects}
            assert {pid for pid in actual if sha(actual[pid].get_raw_data()) != before[pid]} == {796}
            assert actual[796].read_typetree(nodes=node, check_read=True) == tree
            write(ANALYSIS / 'utage-wanted-796.json', tree)
            for edit in edits:
                if edit['object'] == 796 and edit['column'] == 'Text':
                    edit['target'] = targets[f"{edit['sheet']}:{edit['row']}"]
        else:
            shutil.copy2(previous / filename, output)
        manifest = next((r for r in source_manifest if r['path'] == filename)).copy()
        manifest.update(target_sha256=sha(output), target_bytes=output.stat().st_size)
        result.append(manifest)
        print('v3 resource', filename, output.stat().st_size, flush=True)
    write(ANALYSIS / 'utage-cell-edits.json', edits)
    write(ANALYSIS / 'resource-build-manifest.v2.json', source_manifest)
    write(ANALYSIS / 'resource-build-manifest.json', result)
    config = load(ANALYSIS / 'managed-transform-config.json')
    config['output'] = str(stage / 'Managed')
    write(ANALYSIS / 'managed-transform-config.v3.json', config)
    progress('完整页复核完成，生成修订候选', ['62组Br/Next连续页按原生页界合并量测，结尾长动态参数使用实际表项和五字主角名压力值；当前超过行数的组为0。', '修正103条普通框/全屏框元数据，8处仅调整软换行；删除软换行后译文与措辞冻结版一致。', '保留v2候选，以v3继续独立验证；未启动游戏。'])
if __name__ == '__main__':
    main()
