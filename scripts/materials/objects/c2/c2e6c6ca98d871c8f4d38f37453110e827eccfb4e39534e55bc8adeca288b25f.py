"""Independent exact-delta check against the delivered v3 resource and IL baseline."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project_common import *
from build_name_separator_fix import BASE, STAGE, REVISION, FILES, value_at, set_at
from build_fonts import FONT_NODE
from copy import deepcopy
import re
import subprocess
import UnityPy
from UnityPy.helpers.TypeTreeNode import TypeTreeNode

def verify(stage=STAGE, suffix='candidate'):
    changes = load(REVISION / 'resource-edits.v11.json')
    by_asset = {}
    for record in changes:
        by_asset.setdefault(record['asset'], {})[record['path_id']] = record
    resources = []
    for filename in ('sharedassets0.assets', 'resources.assets', 'level0'):
        before_env = UnityPy.load(str(BASE / filename))
        after_env = UnityPy.load(str(stage / filename))
        a = {o.path_id: o for o in before_env.objects}
        b = {o.path_id: o for o in after_env.objects}
        assert set(a) == set(b)
        before_asset, after_asset = (next(iter(before_env.assets)), next(iter(after_env.assets)))
        assert before_asset.unity_version == after_asset.unity_version
        assert [entry.path for entry in before_asset.externals] == [entry.path for entry in after_asset.externals]
        actual_changed = {pid for pid in a if a[pid].get_raw_data() != b[pid].get_raw_data()}
        assert actual_changed == set(by_asset.get(filename, {}))
        for pid, record in by_asset.get(filename, {}).items():
            nodes = TypeTreeNode.from_list(record['nodes'])
            original = a[pid].read_typetree(nodes=nodes, check_read=True)
            candidate = b[pid].read_typetree(nodes=nodes, check_read=True)
            reversed_tree = deepcopy(candidate)
            for edit in record['edits']:
                before = decode(edit['before'])
                after = decode(edit['after'])
                assert value_at(original, edit['path']) == edit['before']
                assert value_at(candidate, edit['path']) == edit['after']
                assert after == before.replace('＝', '·')
                assert len(before) == len(after)
                assert [m.start() for m in re.finditer('\\n', before)] == [m.start() for m in re.finditer('\\n', after)]
                assert re.findall('<[^>]+>', before) == re.findall('<[^>]+>', after)
                assert '=' not in before or before.count('=') == after.count('=')
                assert [i for i, (old, new) in enumerate(zip(before, after)) if old != new] == [i for i, char in enumerate(before) if char == '＝']
                set_at(reversed_tree, edit['path'], edit['before'])
            assert reversed_tree == original, ('Unexpected controls, identities, metadata or UI changes', filename, pid)
        resources.append({'asset': filename, 'changed_objects': sorted(actual_changed), 'unchanged_objects_raw_identical_to_v3': len(a) - len(actual_changed), 'reversing_only_name_separator_edits_restores_full_tree': True, 'sha256': sha(stage / filename)})
        print('VERIFY', filename, 'changed', sorted(actual_changed), flush=True)
    assert sha(stage / 'Managed/Assembly-CSharp.dll') == sha(BASE / 'Managed/Assembly-CSharp.dll')
    font_results = []
    for filename, pids in [('sharedassets0.assets', (804, 805, 809, 811)), ('resources.assets', (477,))]:
        env = UnityPy.load(str(stage / filename))
        objects = {o.path_id: o for o in env.objects}
        for pid in pids:
            font = objects[pid].read_typetree(nodes=FONT_NODE, check_read=True)
            chars = {row['m_Unicode']: row['m_GlyphIndex'] for row in font['m_CharacterTable']}
            glyphs = {row['m_Index']: row for row in font['m_GlyphTable']}
            assert 183 in chars and 65309 in chars
            dot = glyphs[chars[183]]['m_Metrics']['m_HorizontalAdvance']
            equals = glyphs[chars[65309]]['m_Metrics']['m_HorizontalAdvance']
            assert dot <= equals
            font_results.append({'asset': filename, 'path_id': pid, 'middle_dot_unicode': 'U+00B7', 'glyph_present': True, 'middle_dot_advance': dot, 'old_equals_advance': equals, 'advance_does_not_increase': True})
    helpers = ROOT / 'dependencies/mono-cecil-0.11.6/lib/net40'
    subprocess.run([str(helpers / 'PatchNameSeparatorV11.exe'), 'verify', str(BASE / 'Managed/Utage.dll'), str(stage / 'Managed/Utage.dll'), str(REVISION / f'{suffix}-alias-il-verification.json')], check=True)
    subprocess.run([str(helpers / 'VerifyManagedV10.exe'), str(DATA / 'Managed'), str(stage / 'Managed'), str(REVISION / f'{suffix}-managed-verification.json'), str(REVISION / 'managed-transform-config.v11.json')], check=True)
    alias = load(REVISION / f'{suffix}-alias-il-verification.json')
    assert alias['all_checks_passed'] and len(alias['translated_value_edits']) == 12
    for filename, field in [('story-cells.layout.json', 'target'), ('supplementary-cells.prepared.json', 'target_wording'), ('ui-cells.prepared.json', 'target_wording')]:
        old_rows, new_rows = (load(ANALYSIS / filename), load(REVISION / filename))
        assert len(old_rows) == len(new_rows)
        for old, new in zip(old_rows, new_rows):
            assert new[field] == old[field].replace('＝', '·')
            restored = dict(new)
            restored[field] = old[field]
            assert restored == old
            assert '＝' not in new[field]
    old_freeze = load(ANALYSIS / 'release-freeze.json')
    assert all((sha(ANALYSIS / name) == digest for name, digest in old_freeze['analysis_sha256'].items()))
    source_manifest = load(ANALYSIS / 'source-manifest.json')
    assert all((sha(ROOT / row['local']) == row['sha256'] for row in source_manifest))
    assert sha(ANALYSIS / 'translation.sqlite') == '1336b885819dd21ba220632e56b75b58bedc532f652dcf975bb8491c45c967c2'
    report = {'all_checks_passed': True, 'runtime_tested': False, 'target_code_executed': False, 'stage': str(stage), 'resources': resources, 'fonts': font_results, 'logical_display_rows_changed': 75, 'logical_name_separators_replaced': 103, 'translated_alias_values_changed': 12, 'japanese_alias_source_keys_unchanged': True, 'resource_field_edits_including_cache_and_localize_mirrors': sum((len(record['edits']) for record in changes)), 'fullwidth_equals_replacement': 'U+FF1D -> U+00B7', 'existing_middle_dots_preserved': True, 'dynamic_names_tags_newline_positions_and_branch_keys_preserved': True, 'assembly_csharp_identical_to_v3': True, 'default_name_choice_flow_and_original_menu_behavior_preserved': True, 'font_objects_and_atlas_pixels_identical_to_v3': True, 'source_manifest_files_unchanged': len(source_manifest), 'original_database_unchanged': True, 'old_frozen_ledgers_unchanged': True, 'limits': ['Static resources, glyph metrics and managed IL verified; no game launch or GPU test']}
    write(REVISION / f'{suffix}-verification.json', report)
    return report
if __name__ == '__main__':
    report = verify()
    print(json.dumps({key: value for key, value in report.items() if key not in ('resources', 'fonts')}, ensure_ascii=False, indent=2))
