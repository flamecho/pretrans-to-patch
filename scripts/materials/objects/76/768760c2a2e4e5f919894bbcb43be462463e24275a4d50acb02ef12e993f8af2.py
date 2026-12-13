"""Read actual resources/IL, exercise isolated display and stored-choice paths."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
from project_common import *
from build_first_person_fix import BASE, STAGE, REVISION, FILES, LABELS
from build_name_separator_fix import value_at, set_at
from verify_choice_cpu import Cpu
from build_fonts import FONT_NODE
from copy import deepcopy
import subprocess
import UnityPy
from UnityPy.helpers.TypeTreeNode import TypeTreeNode
import numpy as np

class FirstPersonCpu(Cpu):

    def call(self, method, args, new=False):
        if method['name'] == 'CrownChineseDisplayValue':
            config = load(REVISION / 'managed-transform-config.v13.json')
            return config['aliases'].get(args[0], args[0])
        return super().call(method, args, new)

def verify(stage=STAGE, suffix='candidate'):
    helpers = ROOT / 'dependencies/mono-cecil-0.11.6/lib/net40'
    compiler = Path(_ptp_config.value('input_010d6de77a'))
    helper = helpers / 'VerifyFirstPersonV13.exe'
    subprocess.run([str(compiler), '/nologo', '/target:exe', f'/out:{helper}', f"/reference:{helpers / 'Mono.Cecil.dll'}", '/reference:System.Web.Extensions.dll', str(ROOT / 'PatchFirstPerson.cs')], check=True)
    il_path = REVISION / f'{suffix}-first-person-il.json'
    subprocess.run([str(helper), 'verify', str(BASE / 'Managed'), str(stage / 'Managed'), str(il_path)], check=True)
    subprocess.run([str(helpers / 'VerifyManagedV13.exe'), str(DATA / 'Managed'), str(stage / 'Managed'), str(REVISION / f'{suffix}-managed-verification.json'), str(REVISION / 'managed-transform-config.v13.json')], check=True)
    il_reports = load(il_path)
    methods = [m for r in il_reports for m in r['methods']]
    by_name = {m['name']: m for m in methods}
    cfg = load(REVISION / 'managed-transform-config.v13.json')
    aliases = next((m for m in methods if '::CrownChineseBuildAliases(' in m['name']))
    strings = [i['value'] for i in aliases['instructions'] if i['op'] == 'ldstr']
    assert len(strings) == len(cfg['aliases']) * 2
    assert dict(zip(strings[::2], strings[1::2])) == cfg['aliases']
    cpu = FirstPersonCpu({'helpers': methods})
    convert = next((m for m in methods if '::CrownChineseFirstPerson(' in m['name']))
    display = next((m for m in methods if '::CrownChineseDisplayParameter(' in m['name']))
    stored = next((m for m in methods if '::CrownChineseChoiceStoredValue(' in m['name']))
    cases = []
    for key in ('ME', 'PlayerSystemME'):
        for raw in ('僕', '私', '俺', '我', '自定义', '', None):
            expected = '我' if raw in ('僕', '私', '俺') else raw
            result = cpu.run(display, [key, raw])
            assert result == expected
            cases.append({'key': key, 'stored_value': raw, 'visible_result': result})
    for key in ('PlayerName', 'PlayerName_1', 'PlayerName_2', 'PlayerName_3', 'PlayerSystemName'):
        for custom in ('僕', '私', '俺', '我（私）', '私の名前'):
            assert cpu.run(display, [key, custom]) == custom
    for raw in ('僕', '私', '俺', '雷哈特', '', None):
        assert cpu.run(convert, [raw]) == ('我' if raw in ('僕', '私', '俺') else raw)
    plan = load(REVISION / 'resource-edits.v13.json')
    node = TypeTreeNode.from_list(plan['nodes'])
    source_env = UnityPy.load(str(BASE / plan['asset']))
    target_env = UnityPy.load(str(stage / plan['asset']))
    a = {o.path_id: o for o in source_env.objects}
    b = {o.path_id: o for o in target_env.objects}
    assert set(a) == set(b)
    sparse_path = REVISION / 'sparse-glyph-fill.v14.json'
    sparse = load(sparse_path) if sparse_path.exists() else {'fonts': []}
    changed = {pid for pid in a if a[pid].get_raw_data() != b[pid].get_raw_data()}
    sparse_shared = {row[key] for row in sparse['fonts'] if row['asset'] == 'sharedassets0.assets' for key in ('font_path_id', 'texture_path_id')}
    assert changed == {795} | sparse_shared
    old = a[795].read_typetree(nodes=node, check_read=True)
    new = b[795].read_typetree(nodes=node, check_read=True)
    reversed_tree = deepcopy(new)
    for edit in plan['edits']:
        assert value_at(old, edit['path']) == edit['before']
        assert value_at(new, edit['path']) == edit['after']
        set_at(reversed_tree, edit['path'], edit['before'])
    assert reversed_tree == old
    for grid in new['settingList']:
        assert grid['textLength'] == sum((len(s.encode('utf-16-le')) // 2 for row in grid['rows'] for s in row['strings']))
    choice_grid = next((g for g in new['settingList'] if g['name'].endswith(':SelectTbl{}')))
    headers = choice_grid['rows'][0]['strings']
    actual_rows = {r['strings'][0]: dict(zip(headers, r['strings'])) for r in choice_grid['rows']}
    choice_report = []
    for choice in load(REVISION / 'first-person-choices.v13.json'):
        actual = actual_rows[choice['key']]
        assert actual['text'] == choice['visible'] == LABELS[choice['source_text']]
        for field, value in choice['original_fields'].items():
            if field != 'text':
                assert actual[field] == value
        if actual.get('fname') == 'ME':
            internal = actual.get('av') or cpu.run(stored, [choice['key'], actual['text'], 'ME'])
            assert internal == choice['internal_self_reference']
            assert internal in ('僕', '私', '俺') and cpu.run(display, ['ME', internal]) == '我'
            choice_report.append({'key': choice['key'], 'visible_choice': actual['text'], 'selected_internal_value': internal, 'body_visible': '我'})
    assert len(choice_report) == 6
    assert cpu.run(stored, ['unknown', '自定义我', 'ME']) == '自定义我'
    if not sparse['fonts']:
        assert sha(stage / 'resources.assets') == sha(BASE / 'resources.assets')
    assert sha(stage / 'level0') == sha(BASE / 'level0')
    sparse_checks = []
    for filename in ('sharedassets0.assets', 'resources.assets'):
        old_env, new_env = (UnityPy.load(str(BASE / filename)), UnityPy.load(str(stage / filename)))
        old_objs, new_objs = ({o.path_id: o for o in old_env.objects}, {o.path_id: o for o in new_env.objects})
        expected = {795} if filename == 'sharedassets0.assets' else set()
        for row in [r for r in sparse['fonts'] if r['asset'] == filename]:
            pid, texture_id = (row['font_path_id'], row['texture_path_id'])
            expected |= {pid, texture_id}
            before_font = old_objs[pid].read_typetree(nodes=FONT_NODE, check_read=True)
            after_font = new_objs[pid].read_typetree(nodes=FONT_NODE, check_read=True)
            for field, entry in [('m_CharacterTable', row['new_character']), ('m_GlyphTable', row['new_glyph']), ('m_UsedGlyphRects', row['new_used_rect'])]:
                assert after_font[field] == before_font[field] + [entry]
                after_font[field] = before_font[field]
            assert before_font == after_font
            before_pixels = np.asarray(old_objs[texture_id].read().image.getchannel('A'))
            after_pixels = np.asarray(new_objs[texture_id].read().image.getchannel('A'))
            assert before_pixels.shape == after_pixels.shape
            left, top, right, bottom = row['top_left_pixel_rect']
            assert not before_pixels[top:bottom, left:right].any()
            assert sha(after_pixels[top:bottom, left:right].tobytes()) == row['glyph_tile_sha256']
            assert after_pixels[top:bottom, left:right].max() > 128
            masked = after_pixels.copy()
            masked[top:bottom, left:right] = before_pixels[top:bottom, left:right]
            assert np.array_equal(masked, before_pixels)
            sparse_checks.append({'asset': filename, 'font_path_id': pid, 'new_character': '僕', 'all_prior_mappings_metrics_and_pixels_identical': True})
        actual_changed = {pid for pid in old_objs if old_objs[pid].get_raw_data() != new_objs[pid].get_raw_data()}
        assert actual_changed == expected
    choice_evidence = load(ANALYSIS / 'regression-choice-loading-20261207/actual-choice-il.v8.json')
    choice_evidence['helpers'] = [by_name.get(m['name'], m) for m in choice_evidence['helpers']]
    choice_evidence['helpers'].append(stored)
    choice_evidence['helpers'] = list({m['name']: m for m in choice_evidence['helpers']}.values())
    evidence_file = REVISION / f'{suffix}-choice-il.v13.json'
    write(evidence_file, choice_evidence)
    source = (ROOT / 'verify_choice_cpu.py').read_text(encoding='utf-8')
    source = source.replace("cfg = load(ANALYSIS / 'managed-transform-config.v7.json')", "cfg = load(REVISION / 'managed-transform-config.v13.json')")
    source = source.replace("assert records['repaired']['fname'] == records['broken']['fname']", "assert records['repaired']['fname'] == original_assignment")
    source = source.replace("counts['chinese_first_person_assignments_preserved'] += 1", "counts['japanese_first_person_internal_values_preserved'] += 1")
    namespace = {'__name__': 'first_person_branch_verifier', 'REVISION': REVISION}
    exec(compile(source, str(ROOT / 'verify_choice_cpu.py'), 'exec'), namespace)
    choice_cpu = namespace['main'](stage, evidence_file, REVISION / f'{suffix}-all-choice-cpu-verification.json')
    assert choice_cpu['all_checks_passed']
    font_coverage = []
    required = set(''.join(LABELS.values()))
    for filename, pids in [('sharedassets0.assets', (804, 805, 809, 811)), ('resources.assets', (477,))]:
        env = UnityPy.load(str(stage / filename))
        objects = {o.path_id: o for o in env.objects}
        for pid in pids:
            font = objects[pid].read_typetree(nodes=FONT_NODE, check_read=True)
            repertoire = {c['m_Unicode'] for c in font['m_CharacterTable']}
            missing = ''.join(sorted((c for c in required if ord(c) not in repertoire)))
            assert not missing, (filename, pid, missing)
            font_coverage.append({'asset': filename, 'path_id': pid, 'missing': missing})
    freeze = load(ANALYSIS / 'release-freeze.json')
    assert all((sha(ANALYSIS / name) == digest for name, digest in freeze['analysis_sha256'].items()))
    source_manifest = load(ANALYSIS / 'source-manifest.json')
    assert all((sha(ROOT / row['local']) == row['sha256'] for row in source_manifest))
    result = {'all_checks_passed': True, 'runtime_tested': False, 'target_code_executed': False, 'stage': str(stage), 'choices': choice_report, 'all_nine_labels': LABELS, 'parameter_display_cases': cases, 'custom_name_protection_cases': 25, 'all_choice_contexts_verified': choice_cpu['counts']['target_contexts_checked'], 'internal_values_preserved': ['僕', '私', '俺'], 'all_three_body_pronouns': '我', 'other_v4_resource_objects_raw_identical': len(a) - 1, 'font_coverage': font_coverage, 'level0_identical_to_v4': True, 'sparse_glyph_addition_checks': sparse_checks, 'raw_choice_conditions_av_keys_and_default_name_and_menu_methods_preserved': True, 'earlier_source_and_translation_ledgers_untouched': True, 'limits': ['Static actual-IL fragments and resources only; engine calls stubbed; no game launch or GPU/input test']}
    write(REVISION / f'{suffix}-verification.json', result)
    print('First-person verification PASS; all 3 pronouns display 我; raw identities preserved.', flush=True)
    return result
if __name__ == '__main__':
    verify()
