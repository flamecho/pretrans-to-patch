"""Resolve sixteen dictionary row-count conflicts without mechanical cuts.

The 319 frozen bodies remain identical. Only the sixteen reviewed soft-wrap
layouts change. A separate two-entry ledger proposes pronunciation fixes.
No proposals, source resources, databases, or progress files are modified.
"""
from __future__ import annotations
import _ptp_source_config_764740c6c9 as _ptp_config
import hashlib
import importlib.util
import json
import re
import struct
from collections import Counter
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
INPUT = AUDIT / 'dictionary_definition_layout_review_20261204.json'
OUTPUT = AUDIT / 'dictionary_definition_layout_review_20261204_r2.json'
READINGS_OUTPUT = AUDIT / 'dictionary_reading_corrections_20261204.json'
FONT_ROOT = WORK / 'production_fonts_20261204_r3'
AUX = AUDIT / 'aux_translation_proposals.json'
LAYOUTS = _ptp_config.value('layouts_9e6521ed82')

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def mips_listing(data, start, end):
    """Small auditable decoder for ordinary scalar MIPS instructions only."""
    regs = ['zero', 'at', 'v0', 'v1', 'a0', 'a1', 'a2', 'a3', 't0', 't1', 't2', 't3', 't4', 't5', 't6', 't7', 's0', 's1', 's2', 's3', 's4', 's5', 's6', 's7', 't8', 't9', 'k0', 'k1', 'gp', 'sp', 'fp', 'ra']
    lines = []
    for address in range(start, end, 4):
        word = struct.unpack_from('<I', data, address - 142618624)[0]
        op, rs, rt, rd = (word >> 26, word >> 21 & 31, word >> 16 & 31, word >> 11 & 31)
        imm = word & 65535
        signed = imm if imm < 32768 else imm - 65536
        if word == 0:
            text = 'nop'
        elif op in (2, 3):
            text = ('j' if op == 2 else 'jal') + ' ' + hex(address + 4 & 4026531840 | (word & 67108863) << 2)
        elif op == 15:
            text = f'lui {regs[rt]},0x{imm:x}'
        elif op in (8, 9, 10, 11, 12, 13, 14):
            text = {8: 'addi', 9: 'addiu', 10: 'slti', 11: 'sltiu', 12: 'andi', 13: 'ori', 14: 'xori'}[op] + f' {regs[rt]},{regs[rs]},{(signed if op < 12 else hex(imm))}'
        elif op in (4, 5):
            text = ('beq' if op == 4 else 'bne') + f' {regs[rs]},{regs[rt]},' + hex(address + 4 + signed * 4)
        elif op in (32, 33, 35, 36, 37, 40, 41, 43, 49, 57):
            text = {32: 'lb', 33: 'lh', 35: 'lw', 36: 'lbu', 37: 'lhu', 40: 'sb', 41: 'sh', 43: 'sw', 49: 'lwc1', 57: 'swc1'}[op] + f" {(regs[rt] if op not in (49, 57) else 'f' + str(rt))},{signed}({regs[rs]})"
        elif op == 0:
            fn = word & 63
            if fn in (8, 9):
                text = ('jr ' if fn == 8 else 'jalr ') + regs[rs]
            else:
                text = {0: 'sll', 2: 'srl', 3: 'sra', 33: 'addu', 35: 'subu', 36: 'and', 37: 'or', 38: 'xor', 42: 'slt', 43: 'sltu', 10: 'movz', 11: 'movn'}.get(fn, 'R' + str(fn)) + f' {regs[rd]},{regs[rs]},{regs[rt]}' + (f',sh={word >> 6 & 31}' if fn < 4 else '')
        elif op == 17:
            text = f'COP1 fmt={rs} ft={rt} fs={rd} fd={word >> 6 & 31} fn={word & 63}'
        else:
            text = f'UNDECODED op={op} rs={rs} rt={rt} imm={signed}'
        lines.append({'virtual_address': address, 'file_offset': address - 142618624, 'word_hex': f'{word:08x}', 'scalar_decode': text})
    return lines

def native_inventory():
    """Record exact native anchors without inventing their implementation."""
    path = WORK / 'source/PSP_GAME/SYSDIR/EBOOT.BIN.dec'
    data = path.read_bytes()
    header = struct.unpack_from('<16sHHIIIIIHHHHHH', data)
    assert header[0][:6] == b'\x7fELF\x01\x01' and header[2] == 8
    sections = [struct.unpack_from('<IIIIIIIIII', data, header[6] + i * header[11]) for i in range(header[12])]
    strings_section = sections[header[13]]
    names = data[strings_section[4]:strings_section[4] + strings_section[5]]
    ranges = []
    for section in sections:
        name = names[section[0]:].split(b'\x00', 1)[0].decode('ascii', 'replace')
        if section[1] != 8 and section[5]:
            ranges.append({'name': name, 'virtual_address': section[3], 'file_offset': section[4], 'byte_length': section[5]})

    def address(offset):
        matches = [s for s in ranges if s['file_offset'] <= offset < s['file_offset'] + s['byte_length']]
        return matches[0]['virtual_address'] + offset - matches[0]['file_offset'] if len(matches) == 1 else None
    anchors = []
    for name in ('Console', 'getSpaceY', 'setSpaceY', 'getScrollSpeed', 'setScrollSpeed', 'getEraseLeftEndSpace', 'setEraseLeftEndSpace', 'getWarnOverflow', 'setWarnOverflow', 'getFontScaleY', 'setFontScaleY'):
        needle = name.encode('ascii') + b'\x00'
        found, start = ([], 0)
        while (start := data.find(needle, start)) >= 0:
            if start == 0 or not (65 <= data[start - 1] <= 90 or 97 <= data[start - 1] <= 122):
                found.append({'file_offset': start, 'virtual_address': address(start)})
            start += len(needle)
        anchors.append({'native_string': name, 'locations': found})
    return {'path': str(path), 'sha256': sha(path), 'elf_machine': 'MIPS', 'sq_version_ascii': 'Squirrel 2.2.4 stable', 'source_native_properties': anchors, 'native_defaults_proven': False, 'interpretation': 'Exact native registration-name strings prove API existence only. They do not prove constructor defaults, Console print wrapping, line pitch, tab erasure default, scroll overflow behavior or runtime visibility.', 'unresolved': ['Console auto-wrap implementation/default', 'font line pitch plus spaceY default', 'eraseLeftEndSpace default and tabs versus ordinary spaces', 'what happens beyond 128px: clipping, scrolling, or truncation']}

def main():
    inputs = {str(p): sha(p) for p in (INPUT, AUX)}
    original = read(INPUT)
    assert original['baseline_count'] == 319
    unresolved = {x['index'] for x in original['items'] if x['status'].startswith('UNRESOLVED')}
    assert unresolved == set(LAYOUTS), unresolved ^ set(LAYOUTS)
    codes = [read(FONT_ROOT / f'textfont{i}_16_0/readback/textfont{i}_16_0.json')['code'] for i in range(6)]

    def widths(text):
        return [sum((float(code[c]['width']) for c in text)) for code in codes]
    spec = importlib.util.spec_from_file_location('dict_r1_review', AUDIT / 'review_dictionary_definition_layout_20261204.py')
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    items, changes = ([], [])
    controls = helper.TOKEN
    for before in original['items']:
        item = dict(before)
        index = item['index']
        if index in LAYOUTS:
            chosen, reason = LAYOUTS[index]
            lines = chosen.split('|')
            assert ''.join(lines) == item['body_baseline'], (index, 'Frozen body changed')
            assert all(lines) and all((s[0] not in helper.PROHIBIT_START for s in lines[1:]))
            assert controls.findall('\n'.join(lines)) == controls.findall(item['body_baseline'])
            measured = [widths(line) for line in lines]
            maxima = list(map(max, measured))
            assert max(maxima) <= 272, (index, maxima)
            source_indents = item['source_structural_indents']
            continuation_patterns = set(source_indents[1:])
            assert len(continuation_patterns) == 1, (index, 'Nonuniform source continuation indents need review')
            continuation = next(iter(continuation_patterns))
            indents = [source_indents[0]] + [continuation] * (len(lines) - 1)
            target_lines = [prefix + line for prefix, line in zip(indents, lines)]
            assert ''.join((s[len(p):] for s, p in zip(target_lines, indents))) == item['body_baseline']
            new_rows = len(lines)
            change = {'index': index, 'location': item['location'], 'term': item['current_target_term'], 'source_line_count': item['source_line_count'], 'new_line_count': new_rows, 'row_delta': new_rows - item['source_line_count'], 'content_lines': lines, 'line_advance_maxima': maxima, 'reason_for_source_row_exception': reason, 'height_risk': 'ADDITIONAL_ROWS_REQUIRE_NATIVE_OVERFLOW_OR_SCROLL_VERIFICATION' if new_rows > item['source_line_count'] else 'Native pitch/tab behavior still unverified; no row increase.'}
            changes.append(change)
            for key in ('reviewed_lines_not_accepted',):
                item.pop(key, None)
            item.update({'status': 'MANUALLY_REVIEWED_NATURAL_LAYOUT_SOURCE_ROW_EXCEPTION', 'reason': reason, 'content_lines': lines, 'target_lines_with_source_indents': target_lines, 'target': '\n'.join(target_lines), 'target_line_count': new_rows, 'target_structural_indents': indents, 'source_row_count_exception': change, 'break_notes': helper.boundary_notes(lines), 'line_advances_by_font_slot': measured, 'line_advance_maxima': maxima, 'body_changes_after_removing_inserted_newlines_and_exact_source_indents': 0, 'protected_control_sequence_changes': 0, 'source_row_count_and_structural_indent_changes': 'Only row count and repeated original continuation prefix follow the explicitly reviewed natural-layout exception.', 'accepted_scope': 'Static content advances and semantic soft-break review; native height/line pitch/tabs are still unverified.'})
        else:
            assert 'target' in item
            assert item['target'] == before['target']
            item['target_line_count'] = len(item['content_lines'])
            item['target_structural_indents'] = item['source_structural_indents']
        assert ''.join(item['content_lines']) == item['body_baseline']
        assert max(item['line_advance_maxima']) <= 272
        item['height_status'] = 'UNRESOLVED_NATIVE_CONSOLE_LINE_PITCH_AND_TAB_SEMANTICS'
        item['runtime_acceptance'] = 'NOT_TESTED'
        items.append(item)
    assert len({x['location'] for x in items}) == len(items) == 319
    assert all((not x['status'].startswith('UNRESOLVED') for x in items))
    assert inputs == {str(p): sha(p) for p in (INPUT, AUX)}
    report = {k: v for k, v in original.items() if k not in ('items', 'summary', 'script_sha256')}
    report.update({'revision': 'r2', 'source_report': str(INPUT), 'source_report_sha256': inputs[str(INPUT)], 'status': 'ALL_319_STATIC_TEXT_CANDIDATES_NATIVE_HEIGHT_REMAINS_UNVERIFIED', 'rule_update': 'Source row count is preserved when it permits natural breaks. For these sixteen individually reviewed conflicts, semantic integrity takes priority over mechanically preserving source rows. No line-balance objective.', 'summary': dict(Counter((x['status'] for x in items))), 'static_candidate_count': 319, 'unresolved_count': 0, 'unresolved_height_acceptance_count': 319, 'fully_native_geometry_verified_count': 0, 'source_row_exception_count': len(changes), 'source_row_exceptions': changes, 'extra_row_exception_count': sum((x['row_delta'] > 0 for x in changes)), 'reduced_row_exception_count': sum((x['row_delta'] < 0 for x in changes)), 'maximum_target_rows': max((x['target_line_count'] for x in items)), 'unchanged_prior_static_layouts': 303, 'changed_frozen_bodies': 0, 'proven_control_sequence_changes': 0, 'native_console_readonly_inventory': native_inventory(), 'script_sha256': sha(__file__), 'items': items, 'proposals_modified': False, 'game_resources_written': False, 'runtime_tested': False})
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    aux = read(AUX)
    corrections = []
    for index, expected, proposed, term in ((116, 'huáng tiān jiāng', 'huáng tiān jiàng', '煌天将'), (156, 'shí èr tiān jiāng', 'shí èr tiān jiàng', '十二天将')):
        location = f'config/specialdictionary.json:dic.data[{index}].yomi'
        rows = [x for x in aux['items'] if x['surface'] == 'dictionary_reading' and x['location'] == location]
        assert len(rows) == 1 and rows[0]['target'] in (expected, proposed)
        corrections.append({'index': index, 'location': location, 'term': term, 'current': rows[0]['target'], 'expected_previous': expected, 'proposed': proposed, 'status': 'ALREADY_CORRECT_IN_INPUT' if rows[0]['target'] == proposed else 'PROPOSED_NOT_APPLIED', 'reason': '天将为神将称号，将取将帅义jiàng；本地词库天兵天将亦为tiān bīng tiān jiàng。不能把将军的jiāng机械替换。'})
    ledger = {'date': '2026-12-04', 'scope': 'Two explicitly reviewed Mandarin dictionary-reading corrections', 'aux_proposals_path': str(AUX), 'aux_proposals_sha256': sha(AUX), 'items': corrections, 'proposals_modified': False, 'native_resources_modified': False, 'font_character_check': 'Only final tone-marked a changes from ā to à; final font corpus/actual glyph lookup must be rechecked by parent before writing.', 'review_script_sha256': sha(__file__)}
    READINGS_OUTPUT.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    assert inputs == {str(p): sha(p) for p in (INPUT, AUX)}
    print(json.dumps({k: report[k] for k in ('static_candidate_count', 'source_row_exception_count', 'extra_row_exception_count', 'reduced_row_exception_count', 'maximum_target_rows', 'unresolved_height_acceptance_count')}, ensure_ascii=False, indent=2))
    print(str(OUTPUT))
    print(str(READINGS_OUTPUT))
if __name__ == '__main__':
    main()
