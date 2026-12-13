"""A source-scoped dictionary reading repair, separate from soft-wrap-only edits."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project_common import *
from build_resources import set_grid_cell, normalize_text_length, UTAGE_NODES
from UnityPy.helpers.TypeTreeNode import TypeTreeNode
import shutil
import UnityPy

def main():
    previous = ROOT / 'build/candidate-v4/The_Hand_of_the_Crownbearer_Data'
    stage = ROOT / 'build/candidate-v5/The_Hand_of_the_Crownbearer_Data'
    if stage.exists():
        assert {p.name for p in stage.iterdir()} == {'resources.assets', 'level0'}
        assert all((sha(stage / f) == sha(previous / f) for f in ('resources.assets', 'level0')))
    else:
        stage.mkdir(parents=True)
        for filename in ('resources.assets', 'level0'):
            shutil.copy2(previous / filename, stage / filename)
    supplementary = load(ANALYSIS / 'supplementary-cells.prepared.json')
    row = next((r for r in supplementary if r['sheet'] == 'Dic2Tbl{}' and r['key'] == '602' and (r['column'] == 'text')))
    correction_path = ANALYSIS / 'late-wording-corrections.json'
    old = load(correction_path)[0]['before'] if correction_path.exists() else row['target_wording']
    new = old.replace('（とか）', '').replace('（つちぶた）', '')
    assert new != old and '（とか）' in old and ('（つちぶた）' in old)
    assert row['target_wording'] in (old, new)
    row['target_wording'] = new
    write(ANALYSIS / 'supplementary-cells.prepared.json', supplementary)
    write(ANALYSIS / 'late-wording-corrections.json', [{'sheet': row['sheet'], 'row': row['row'], 'key': row['key'], 'source': row['source'], 'before': old, 'after': new, 'reason': 'Remove leftover Japanese parenthetical readings; keep translated Chinese animal names and all other wording', 'scope': 'Wording correction before final release freeze, not a layout-only edit'}])
    aliases = load(ANALYSIS / 'display-localization-aliases.json')
    assert aliases[row['source']] in (old, new)
    aliases[row['source']] = new
    write(ANALYSIS / 'display-localization-aliases.json', aliases)
    extra = load(ANALYSIS / 'utage-localization-alias-rows.json')
    aliasrow = next((r for r in extra if r['strings'][0] == row['source']))
    assert aliasrow['strings'][1] in (old, new)
    aliasrow['strings'][1] = new
    write(ANALYSIS / 'utage-localization-alias-rows.json', extra)
    env = UnityPy.load(str(previous / 'sharedassets0.assets'))
    asset = next(iter(env.assets))
    objects = {o.path_id: o for o in env.objects}
    before = {pid: sha(o.get_raw_data()) for pid, o in objects.items()}
    node = TypeTreeNode.from_list(UTAGE_NODES['795'])
    tree = objects[795].read_typetree(nodes=node, check_read=True)
    grid = next((g for g in tree['settingList'] if g['name'].endswith(':Dic2Tbl{}')))
    set_grid_cell(grid, row['row'], row['column'], old, new)
    normalize_text_length(grid)
    localize = next((g for g in tree['settingList'] if g['name'].endswith(':Localize')))
    targetrow = next((r for r in localize['rows'] if r['strings'] and r['strings'][0] == row['source']))
    assert targetrow['strings'][1] == old
    targetrow['strings'][1] = new
    normalize_text_length(localize)
    objects[795].save_typetree(tree, nodes=node)
    target = stage / 'sharedassets0.assets'
    target.write_bytes(asset.save())
    actual = {o.path_id: o for o in UnityPy.load(str(target)).objects}
    assert {pid for pid in actual if sha(actual[pid].get_raw_data()) != before[pid]} == {795}
    assert actual[795].read_typetree(nodes=node, check_read=True) == tree
    write(ANALYSIS / 'utage-wanted-795.json', tree)
    edits = load(ANALYSIS / 'utage-cell-edits.json')
    edit = next((r for r in edits if r['object'] == 795 and r['sheet'] == row['sheet'] and (r['row'] == row['row']) and (r['column'] == row['column'])))
    assert edit['target'] == old
    edit['target'] = new
    write(ANALYSIS / 'utage-cell-edits.json', edits)
    manifest = load(ANALYSIS / 'resource-build-manifest.json')
    write(ANALYSIS / 'resource-build-manifest.v4.json', manifest)
    manifest[0].update(target_sha256=sha(target), target_bytes=target.stat().st_size)
    write(ANALYSIS / 'resource-build-manifest.json', manifest)
    config = load(ANALYSIS / 'managed-transform-config.v3.json')
    config.update(output=str(stage / 'Managed'), aliases=aliases)
    write(ANALYSIS / 'managed-transform-config.v5.json', config)
    print('v5 resource source-scoped dictionary repair saved and reopened', flush=True)
if __name__ == '__main__':
    main()
