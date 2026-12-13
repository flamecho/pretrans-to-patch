"""Final isolated revision: acyclic font fallback and a dynamic ending soft break."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project_common import *
from build_resources import set_grid_cell, normalize_text_length, UTAGE_NODES
from build_fonts import FONT_NODE
from layout_story import Metrics, wrap
from UnityPy.helpers.TypeTreeNode import TypeTreeNode
import shutil
import UnityPy

def main():
    previous = ROOT / 'build/candidate-v3/The_Hand_of_the_Crownbearer_Data'
    stage = ROOT / 'build/candidate-v4/The_Hand_of_the_Crownbearer_Data'
    assert not stage.exists()
    shutil.copytree(previous, stage)
    destination = stage / 'sharedassets0.assets'
    destination.rename(stage / 'sharedassets0.assets.before-final-review')
    env = UnityPy.load(str(previous / 'sharedassets0.assets'))
    asset = next(iter(env.assets))
    objects = {o.path_id: o for o in env.objects}
    before = {pid: sha(obj.get_raw_data()) for pid, obj in objects.items()}
    font = objects[811].read_typetree(nodes=FONT_NODE, check_read=True)
    font['m_FallbackFontAssetTable'] = []
    objects[811].save_typetree(font, nodes=FONT_NODE)
    node = TypeTreeNode.from_list(UTAGE_NODES['795'])
    chapter = objects[795].read_typetree(nodes=node, check_read=True)
    supplement = next((r for r in load(ANALYSIS / 'supplementary-cells.prepared.json') if r['sheet'] == 'EndrollTbl{}' and r['key'] == 'result_3'))
    source = supplement['target_wording']
    target, widths, phrase = wrap(source, Metrics(), 970, 1)
    assert not phrase and max(widths) <= 970
    assert source.replace('\n', '') == target.replace('\n', '')
    grid = next((g for g in chapter['settingList'] if g['name'].endswith(':EndrollTbl{}')))
    set_grid_cell(grid, supplement['row'], 'text', source, target)
    normalize_text_length(grid)
    objects[795].save_typetree(chapter, nodes=node)
    destination.write_bytes(asset.save())
    actual = {o.path_id: o for o in UnityPy.load(str(destination)).objects}
    assert {pid for pid in actual if sha(actual[pid].get_raw_data()) != before[pid]} == {795, 811}
    assert actual[795].read_typetree(nodes=node, check_read=True) == chapter
    assert actual[811].read_typetree(nodes=FONT_NODE, check_read=True) == font
    write(ANALYSIS / 'utage-wanted-795.json', chapter)
    edits = load(ANALYSIS / 'utage-cell-edits.json')
    edit = next((r for r in edits if r['object'] == 795 and r['sheet'] == 'EndrollTbl{}' and (r['row'] == supplement['row']) and (r['column'] == 'text')))
    edit['target'] = target
    write(ANALYSIS / 'utage-cell-edits.json', edits)
    write(ANALYSIS / 'supplementary-layout.json', [{'sheet': supplement['sheet'], 'row': supplement['row'], 'column': 'text', 'key': 'result_3', 'target_wording': source, 'target': target, 'line_widths': widths, 'reason': 'Dynamic ending macro is intact; newline placed at sentence boundary in its value'}])
    manifest = load(ANALYSIS / 'resource-build-manifest.json')
    write(ANALYSIS / 'resource-build-manifest.v3.json', manifest)
    manifest[0].update(target_sha256=sha(destination), target_bytes=destination.stat().st_size)
    write(ANALYSIS / 'resource-build-manifest.json', manifest)
    page = load(ANALYSIS / 'layout-page-review.json')
    page['dynamic_ending_value_soft_wrap'] = str(ANALYSIS / 'supplementary-layout.json')
    page['dynamic_ending_no_split_word'] = 'result_3 now explicitly breaks after a complete sentence instead of native split inside 是否'
    write(ANALYSIS / 'layout-page-review.json', page)
    print('Final v4 resources reopened; dynamic ending', repr(target), 'widths', widths)
if __name__ == '__main__':
    main()
