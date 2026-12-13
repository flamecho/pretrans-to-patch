"""Read-only independent closure for the final native/PSP text additions.

Only this script's new audit JSON is written.  Capacities are taken from this
ELF's actual bounded-copy calls, not general PSP SDK size assumptions.
"""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import copy
import hashlib
import json
import re
import struct
import sys
from collections import Counter
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
OUTPUT = AUDIT / 'final_supplemental_text_validation_20261204.json'
ELF = WORK / 'source/PSP_GAME/SYSDIR/EBOOT.BIN.dec'
BASE = 142618624
sys.path.insert(0, str(AUDIT / 'local_native_analysis'))
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_LITTLE_ENDIAN, CS_MODE_MIPS32
import build_script_visible_text_20261204 as script
from build_keyboard_label_raw_20261204 import RawArrayStringPSB

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def main():
    assert not OUTPUT.exists(), 'Preserve prior versioned evidence'
    watched = [ELF, AUDIT / 'production_font_corpus_20261204_r3.json', AUDIT / 'script_visible_translation_proposals_20261204_r2.json', AUDIT / 'native_psp_visible_supplemental_proposals_20261204.json', AUDIT / 'native_umd_fatal_translation_proposal_20261204.json', AUDIT / 'native_system_coverage_readonly_20261204.json']
    baseline_inputs = {str(p): sha(p) for p in watched}
    elf = ELF.read_bytes()
    assert sha(ELF) == 'd5d7a8aa09a19b6866532397a825bba0190b42ecbca4632f19a54a3baad7aa55'
    config_a = WORK / 'production_config_archive_20261204_r1/readback'
    config_b = WORK / 'production_config_archive_20261204_r2/readback'
    index_a, index_b = (read(p / 'config_info.psb.m.json') for p in (config_a, config_b))
    assert set(index_a['file_info']) == set(index_b['file_info']) and len(index_b['file_info']) == 11
    config_results = []
    for member in index_b['file_info']:
        a, b = (p / 'config' / f'{member}.psb.m.json' for p in (config_a, config_b))
        if not a.exists():
            assert member in ('dummy', 'name') and (not b.exists())
            continue
        assert read(a) == read(b), (member, 'Existing translated JSON changed')
        config_results.append({'member': member, 'r1_json_sha256': sha(a), 'r2_json_sha256': sha(b), 'semantic_equality': True})
    assert len(config_results) == 9
    dummy_a, dummy_b = (p / 'config/dummy.psb.m' for p in (config_a, config_b))
    assert dummy_a.read_bytes() == dummy_b.read_bytes()
    name_a, name_b = (p / 'config/name.psb.m' for p in (config_a, config_b))
    old_name, new_name = (name_a.read_bytes(), name_b.read_bytes())
    assert len(old_name) == len(new_name) == 11136
    diffs = [i for i, (a, b) in enumerate(zip(old_name, new_name)) if a != b]
    assert diffs == [10937, 10938, 10939]
    assert old_name[10937:10940] == '記'.encode('utf-8')
    assert new_name[10937:10940] == '符'.encode('utf-8')
    old_root, new_root = (RawArrayStringPSB(old_name), RawArrayStringPSB(new_name))
    expected_root = copy.deepcopy(old_root.root)
    assert expected_root[54][0] == '記'
    expected_root[54][0] = '符'
    assert expected_root == new_root.root
    assert len(old_root.root) == len(new_root.root) == 55
    assert len(old_root.strings) == len(new_root.strings) == 98
    proposals = read(AUDIT / 'script_visible_translation_proposals_20261204_r2.json')
    supplement = read(AUDIT / 'native_psp_visible_supplemental_proposals_20261204.json')
    assert proposals['records'] == len(proposals['items']) == 54
    assert supplement['count'] == len(supplement['items']) == 5
    assert set((x['literal_index'] for x in supplement['items'])) == {22, 24, 26, 39, 41}
    assert all((x['function_path'] == 'main/52:constructor' for x in supplement['items']))
    translated_files = {x['file']: x for x in proposals['files']}
    assert len(translated_files) == 8
    script_old = WORK / 'production_script_archive_20261204_r1/readback/script'
    script_new = WORK / 'production_script_archive_20261204_r2/readback/script'
    script_index = read(script_new.parent / 'script_info.psb.m.json')
    assert len(script_index['file_info']) == 43
    original_functions, final_functions = ({}, {})
    native_members = []
    for member in script_index['file_info']:
        filename = f'{member}.psb'
        actual = script_new / f'{member}.nut.m'
        original = WORK / 'plain/script_psb' / filename
        expected = WORK / 'production_script_literals_20261204_r3' / filename if filename in translated_files else original
        assert actual.read_bytes() == expected.read_bytes(), (member, 'Raw archive readback differs')
        if filename in translated_files:
            assert sha(actual) == translated_files[filename]['target_sha256']
        else:
            assert actual.read_bytes() == original.read_bytes()
        original_functions[filename] = dict(script.functions(script.parse(original.read_bytes())))
        final_functions[filename] = dict(script.functions(script.parse(actual.read_bytes())))
        native_members.append({'member': member, 'native_readback_sha256': sha(actual), 'bytes': actual.stat().st_size, 'translated': filename in translated_files, 'functions_reparsed': len(final_functions[filename])})
    assert sum((x['translated'] for x in native_members)) == 8
    allowed = {}
    for item in proposals['items']:
        match = re.fullmatch('script/([^:]+):(.+)\\.literal\\[(\\d+)\\]', item['location'])
        assert match
        filename, fname, index = (match[1], match[2], int(match[3]))
        funcs = original_functions[filename]
        if 'function_path' in item:
            path = item['function_path']
            assert funcs[path].literals[index] == ('str', item['source'])
        else:
            matches = [path for path, f in funcs.items() if f.name[1] == fname and index < len(f.literals) and (f.literals[index] == ('str', item['source']))]
            assert len(matches) == 1
            path = matches[0]
        key = (filename, path, index)
        assert key not in allowed
        allowed[key] = item['target']
    assert len(allowed) == 54
    function_count, instruction_count, literal_count = (0, 0, 0)
    skip = {'funcs', 'literals', 'instr_pos', 'tail_start'}
    for filename, before in original_functions.items():
        after = final_functions[filename]
        assert before.keys() == after.keys()
        for path, f in before.items():
            g = after[path]
            function_count += 1
            instruction_count += len(f.instr)
            literal_count += len(f.literals)
            for k, v in vars(f).items():
                if k not in skip:
                    assert getattr(g, k) == v, (filename, path, k)
            assert len(f.literals) == len(g.literals)
            for i, old in enumerate(f.literals):
                target = ('str', allowed[filename, path, i]) if (filename, path, i) in allowed else old
                assert g.literals[i] == target, (filename, path, i)
    supplement_changes = {}
    for item in supplement['items']:
        supplement_changes[item['function_path'], item['literal_index']] = ('str', item['target'])
    before = dict(script.functions(script.parse((script_old / 'override.nut.m').read_bytes())))
    after = final_functions['override.psb']
    changed = []
    for path, f in before.items():
        g = after[path]
        for k, v in vars(f).items():
            if k not in skip:
                assert getattr(g, k) == v, (path, k, 'Supplement instruction/metadata drift')
        for i, old in enumerate(f.literals):
            expected = supplement_changes.get((path, i), old)
            assert g.literals[i] == expected
            if g.literals[i] != old:
                changed.append({'function': path, 'index': i, 'source': old[1], 'target': g.literals[i][1]})
    assert len(changed) == 5
    for member in script_index['file_info']:
        if member != 'override':
            assert (script_new / f'{member}.nut.m').read_bytes() == (script_old / f'{member}.nut.m').read_bytes()
    corpus_path = AUDIT / 'production_font_corpus_20261204_r3.json'
    required = set(read(corpus_path)['required_characters'])
    fatal = read(AUDIT / 'native_umd_fatal_translation_proposal_20261204.json')
    controls = lambda text: re.findall('%%|%[A-Za-z]|\\$[A-Za-z_][A-Za-z0-9_.]*;|\\$[A-Za-z]', text)
    target_checks = []
    for item in proposals['items'] + [{'location': 'config/name:root[54][0]', 'source': '記', 'target': '符'}, fatal]:
        missing = sorted({c for c in item['target'] if ord(c) >= 32} - required)
        assert not missing
        assert controls(item['source']) == controls(item['target'])
        target_checks.append({'location': item.get('location', f"EBOOT@{fatal['offset_hex']}"), 'target': item['target'], 'utf8_bytes': len(item['target'].encode('utf-8')), 'missing_from_corpus': [], 'control_sequence': controls(item['target'])})
    fatal_start = fatal['offset']
    assert elf[fatal_start:fatal_start + fatal['source_payload_bytes']] == fatal['source'].encode('utf-8')
    assert elf[fatal_start + fatal['source_payload_bytes']] == 0
    assert len(fatal['target'].encode('utf-8')) + 1 <= fatal['owned_capacity_including_nul']
    assert fatal['source'].count('\n') == fatal['target'].count('\n') == 2
    md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
    words = {143711624: 613417064, 143711632: 604374424, 143711664: 604177816, 143711668: 2921529448, 143711768: 639893696, 143711772: 604373118, 143711776: 237356252, 143711780: 2355429388, 143711788: 639893824, 143711792: 604373118, 143711796: 237356252, 143711800: 2355429396, 143711808: 639893952, 143711812: 604374014, 143711816: 237356252, 143711820: 2355429400, 143711828: 33562657, 143711836: 237366486, 143712192: 170206784, 143712196: 612630540, 143712208: 170206784, 143712212: 612630548, 143710856: 170206784, 143710860: 612630552, 143670692: 637796592, 143670696: 604373119, 143670700: 2355429392, 143670716: 637796720, 143670720: 604373119, 143670728: 2355429416, 143670736: 637796848, 143670740: 604374015, 143670748: 2355429420, 143668268: 237366496, 143668272: 612630640}
    assertions = []
    for va, expected in words.items():
        actual = struct.unpack_from('<I', elf, va - BASE)[0]
        assert actual == expected, (hex(va), hex(actual))
        ins = list(md.disasm(elf[va - BASE:va - BASE + 4], va))[0]
        assertions.append({'va': f'0x{va:08x}', 'word': f'{actual:08x}', 'decode': f'{ins.mnemonic} {ins.op_str}'})

    def disasm(lo, hi):
        return [{'va': f'0x{x.address:08x}', 'word': x.bytes.hex(), 'decode': f'{x.mnemonic} {x.op_str}'} for x in md.disasm(elf[lo - BASE:hi - BASE], lo)]
    h = struct.unpack_from('<16sHHIIIIIHHHHHH', elf)
    sections = [struct.unpack_from('<10I', elf, h[6] + i * h[11]) for i in range(h[12])]
    sn = sections[h[13]]
    names = elf[sn[4]:sn[4] + sn[5]]
    stub = next((s for s in sections if names[s[0]:].split(b'\x00', 1)[0] == b'.lib.stub'))
    imports = {}
    for pos in range(stub[4], stub[4] + stub[5], 20):
        name, ver, attr, ln, var, count, nids, stubs = struct.unpack_from('<IHHBBHII', elf, pos)
        assert ln == 5
        for va in (144159576, 144159616):
            if stubs <= va < stubs + count * 8:
                library = elf[name - BASE:elf.index(0, name - BASE)].decode('ascii')
                nid = struct.unpack_from('<I', elf, nids - BASE + (va - stubs) // 8 * 4)[0]
                imports[f'0x{va:08x}'] = {'library': library, 'nid': f'0x{nid:08x}'}
    assert imports == {'0x0897b358': {'library': 'sceUtility', 'nid': '0x24ac31eb'}, '0x0897b380': {'library': 'sceUtility', 'nid': '0x50c4cd57'}}
    literal_targets = {x['literal_index']: x['target'] for x in supplement['items']}
    for i, limit in [(22, 126), (24, 126), (26, 1022)]:
        assert len(literal_targets[i].encode('utf-8')) <= limit
    assert len(literal_targets[22].encode('utf-8')) <= 127
    for va, text in [(144178824, 'setTitle'), (144178912, 'setComment'), (144178936, 'setDetail')]:
        assert elf[va - BASE:va - BASE + len(text) + 1] == text.encode() + b'\x00'
    native_coverage_path = AUDIT / 'native_system_coverage_readonly_20261204.json'
    native_coverage = read(native_coverage_path)
    assert native_coverage['source_elf_sha256'] == sha(ELF)
    assert 'native_psp_savedata_fields' in native_coverage
    capacities = {'installer': {'parameter_base': 'utility object+0x68', 'zero_initialized_bytes': 1432, 'title': {'source': 'manager+0xc', 'destination': 'utility+0xc0', 'field_span_bytes': 128, 'observed_copy_limit_bytes': 126, 'target_utf8_bytes': 32}, 'comment': {'source': 'manager+0x14', 'destination': 'utility+0x140', 'field_span_bytes': 128, 'observed_copy_limit_bytes': 126, 'target_utf8_bytes': 12}, 'detail': {'source': 'manager+0x18', 'destination': 'utility+0x1c0', 'field_span_bytes': 1024, 'observed_copy_limit_bytes': 1022, 'target_utf8_bytes': 50}, 'boundary_basis': 'Adjacent destination starts differ by0x80/0x80; detail ends before object+0x5c0 status byte. The entireparameter block was zeroed; actual strncpy limits reserve two trailing zeros.', 'setters': 'setTitle wrapper0x0886c288->0x0890dfc0->string assignment to+0xc; setComment wrapper0x0886c070->0x0890dfd0->+0x14; setDetail wrapper0x0886bf64->0x0890da88->+0x18. String assignment is0x08949900, not a fixed embedded char array.'}, 'savedata': {'parameter_base': 'utility object+0x70', 'TITLE': {'source': 'manager+0x10', 'destination': 'utility+0xf0', 'observed_copy_limit_bytes': 127, 'target_utf8_bytes': 32}, 'SAVEDATA_TITLE': {'source': 'segment+0x28', 'destination': 'utility+0x170', 'observed_copy_limit_bytes': 127, 'target_new_translation_applied': False}, 'SAVEDATA_DETAIL': {'source': 'segment+0x2c', 'destination': 'utility+0x1f0', 'observed_copy_limit_bytes': 1023, 'target_new_translation_applied': False}, 'note': 'Only theactually used manager TITLE changes. Source literals14/16/18/20 assignsegment comment/detail only underPS3 branch; no newPSP Japanese value is asserted.'}, 'imports': imports, 'machine_word_assertions': assertions, 'bounded_disassembly': {'install_parameter_zero_and_copies': disasm(143711616, 143711844), 'savedata_copies': disasm(143670688, 143670752), 'savedata_import_call': disasm(143668252, 143668276), 'install_setter_registration': disasm(143051876, 143052316), 'title_wrapper': disasm(143049352, 143049400), 'comment_wrapper': disasm(143048816, 143048864), 'detail_wrapper': disasm(143048548, 143048596), 'bounded_copy_implementation': disasm(144118640, 144118880)}, 'prior_savedata_audit': {'path': str(native_coverage_path), 'sha256': sha(native_coverage_path)}}
    for archive in ('production_config_archive_20261204_r2', 'production_script_archive_20261204_r2'):
        report = read(WORK / archive / 'archive_validation.json')
        kind = 'config' if 'config' in archive else 'script'
        body = WORK / archive / 'pack' / f'{kind}_body.bin'
        info = WORK / archive / 'pack' / f'{kind}_info.psb.m'
        assert sha(body) == report.get('body_sha256', report.get('script_body_sha256'))
        assert sha(info) == report.get('info_sha256', report.get('script_info_sha256'))
    assert {str(p): sha(p) for p in watched} == baseline_inputs
    report = {'date': '2026-12-04', 'status': 'PASS', 'runtime_tested': False, 'resources_modified': False, 'config': {'r1': str(config_a), 'r2': str(config_b), 'structured_json_semantically_identical': config_results, 'dummy_raw_sha256': sha(dummy_b), 'dummy_raw_byte_identical': True, 'name_raw': {'source_sha256': sha(name_a), 'target_sha256': sha(name_b), 'bytes': len(new_name), 'source_label': '記', 'target_label': '符', 'changed_offsets': diffs, 'parsed_root_exact_except_root54_0': True, 'all_other_bytes_identical': True}}, 'script': {'archive_members': 43, 'translated_members': 8, 'unchanged_members': 35, 'translated_literals': 54, 'raw_readback_members': native_members, 'all_functions_reparsed': function_count, 'all_instructions_compared_to_original': instruction_count, 'all_literals_compared_to_original': literal_count, 'only_54_allowed_literals_differ_from_original': True, 'new_release_vs_r1_only_five_override_literals_changed': changed, 'other_42_members_byte_identical_to_r1': True, 'all_function_metadata_and_instruction_tuples_unchanged': True}, 'corpus_sha256': sha(corpus_path), 'supplemental_targets_and_all54_literal_controls': target_checks, 'target_characters_missing_from_corpus': 0, 'protected_control_sequence_changes': 0, 'native_umd_fatal_target': {'source_bytes': fatal['source_payload_bytes'], 'owned_capacity_including_nul': fatal['owned_capacity_including_nul'], 'target_utf8_bytes': len(fatal['target'].encode('utf-8')), 'fits_original_slot': True, 'source_asserted_exact': True, 'line_break_count_preserved': 2, 'application_state': 'This report verifies the proposal and source slot only. Refer to separate EBOOT build/readback evidence for application.', 'font_limit': 'PSP systemdialog font path; corpuscoverage does not establish firmware glyphsupport.'}, 'native_metadata_capacities': capacities, 'inputs_unchanged': True, 'input_sha256': baseline_inputs, 'script_sha256': sha(__file__)}
    with OUTPUT.open('x', encoding='utf-8', newline='\n') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
        f.write('\n')
    assert read(OUTPUT) == report
    print(json.dumps({'status': 'PASS', 'output': str(OUTPUT), 'sha256': sha(OUTPUT), 'config_json_exact': 9, 'dummy_exact': True, 'keyboard_only_3_bytes': diffs, 'script_members': 43, 'translated_literals': 54, 'functions_checked': function_count, 'instructions_checked': instruction_count, 'supplemental_changes': 5, 'native_machine_assertions': len(assertions), 'installer_copy_limits': [126, 126, 1022]}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
