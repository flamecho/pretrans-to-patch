"""Independently reopen the delivered ZIP and audit native readers and frozen text."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_7959bc26cb as _ptp_config
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
import copy
import hashlib
import json
import re
import shutil
import struct
import sys
import zipfile
from intake import ROOT, REPORT, SCRIPTS, identity, save, progress
from _lib import bezel_voltage as B
from _lib import lua52
from audit_current_text import appended_pool_scb
from inventory_remaining_surfaces import sarc_members, flyt_text
from native_font_sample import NativeFont
from audit_native_font import decode_sheets
from build_text_revision import BASE, UI_TRANSLATIONS
from supplement_dynamic_prompts import ROLE_NAMES, STATIC_WRAPS, abx

def main():
    pending = json.loads((REPORT / '成品待核验.json').read_text('utf-8'))
    archive = Path(pending['path'])
    assert identity(archive)['sha256'] == pending['sha256']
    selected = {r['id'] for r in json.loads((ROOT / 'source_audit/scripts.json').read_text('utf-8'))}
    wraps = {(r['script'], r['pool_index']): r for r in json.loads((ROOT / 'text_revision_v3_final/soft_wrap_ledger.json').read_text('utf-8'))}
    supplements = json.loads((ROOT / 'text_revision_v3_final/translation_supplements.json').read_text('utf-8'))
    word_changes = {(r['script'], r['pool_index']): r['target'] for r in supplements if 'script' in r}
    prefix = 'atmosphere/contents/01008AF00EA12000/romfs/Archive/'
    with zipfile.ZipFile(archive) as package:
        assert package.testzip() is None
        total_zip_members = len(package.namelist())
        assert len(package.namelist()) == len(set(package.namelist()))
        assert not any((n.lower().endswith(('.nsp', '.nca', '.tik', '.keys', '.exe')) for n in package.namelist()))
        manifest = json.loads(package.read('发布清单.json'))
        payload = {Path(r['path']).name: package.read(r['path']) for r in manifest['payload_files']}
        assert len(payload) == 13
        for row in manifest['payload_files']:
            assert hashlib.sha256(package.read(row['path'])).hexdigest() == row['sha256']
        fp = payload['font.nxonnx32.jaJP.bea']
        fm, = B.members(fp)
        native_font_bytes = B.unpack(fp, fm)
        assert native_font_bytes == (ROOT / 'font_full_v3r2/main.bffnt').read_bytes()
        font = NativeFont(native_font_bytes)
        sheets = decode_sheets(font)
        metrics = {}
        for cp, index in font.font.char_map.items():
            _, sheet, x, y = font.box(chr(cp))
            mask = sheets[sheet].crop((x, y, x + 55, y + 62))
            w = font.font.get_char_width(index)
            metrics[chr(cp)] = {'left': w.left, 'advance': w.char_width, 'bbox': mask.getbbox(), 'sha256': hashlib.sha256(mask.tobytes()).hexdigest()}
        approval = json.loads((REPORT / '字体浅色描边预览_v3.json').read_text('utf-8'))
        for row in approval['samples']:
            assert metrics[row['char']]['sha256'] == row['native_decoded_sha256']
        required = set()
        nonprinting_format_characters = set()
        tokens = re.compile('#NAME\\[[12]\\]')

        def width(text, stress=True):
            text = tokens.sub(lambda m: '刘慕容司徒' if stress else '立花' if m.group(0) == '#NAME[1]' else '夏美', text)
            pen = right = 0
            for c in text:
                if c == '\u200b':
                    assert c in metrics and metrics[c]['advance'] == 1 and (metrics[c]['bbox'] is None)
                    nonprinting_format_characters.add('U+200B (blank, baseline advance=1)')
                    pen += 1
                    continue
                required.add(c)
                assert c in metrics, ('missing glyph', c)
                m = metrics[c]
                assert m['bbox'] is not None or c.isspace(), ('blank glyph', c)
                if m['bbox']:
                    right = max(right, pen + m['left'] + m['bbox'][2])
                pen += m['advance']
            return max(right, pen)
        baseline = (BASE / 'script.nxonnx32.bea').read_bytes()
        original = (ROOT / 'original_romfs/Archive/script.nxonnx32.bea').read_bytes()
        final = payload['script.nxonnx32.bea']
        old_map, original_map, new_map = [{m[0]: m for m in B.members(d)} for d in (baseline, original, final)]
        assert old_map.keys() == new_map.keys() == original_map.keys()
        counters = Counter()
        row_counts = Counter()
        max_width = 0
        for name, om in old_map.items():
            nm = new_map[name]
            sid = Path(name).stem
            if not name.startswith('script/ja/') or sid not in selected:
                assert baseline[om[3]:om[3] + om[1]] == final[nm[3]:nm[3] + nm[1]]
                rm = original_map[name]
                assert B.unpack(original, rm) == B.unpack(final, nm)
                counters['untouched_other_volume_or_English_members'] += 1
                continue
            before_raw, after_raw = (B.unpack(baseline, om), B.unpack(final, nm))
            original_strings, original_commands, original_labels = B.scb(B.unpack(original, original_map[name]))
            (before, commands, labels), _ = appended_pool_scb(before_raw)
            (after, new_commands, new_labels), _ = appended_pool_scb(after_raw)
            assert len(before) == len(after) == len(original_strings) and commands == new_commands == original_commands and (labels == new_labels == original_labels)
            allowed = {si for ss, si in wraps if ss == sid} | {si for ss, si in word_changes if ss == sid}
            for i, (a, b) in enumerate(zip(before, after)):
                if i not in allowed:
                    assert a == b
                else:
                    frozen = word_changes.get((sid, i), a)
                    assert b.replace('\n', '') == frozen
                    assert tokens.findall(b) == tokens.findall(original_strings[i])
                    if (sid, i) in wraps:
                        assert b == wraps[sid, i]['wrapped']
            inverted = bytearray(after_raw[:len(before_raw)])
            index, ilen = struct.unpack_from('<II', before_raw, 24)
            inverted[index:index + ilen] = before_raw[index:index + ilen]
            inverted[36:40] = before_raw[36:40]
            assert bytes(inverted) == before_raw
            for _, op, args in commands:
                if op in (11, 12):
                    indices = args[:1]
                    kind = 'name' if op == 11 else 'body'
                elif op == 19:
                    indices, kind = (args[::3], 'choice')
                else:
                    continue
                for si in indices:
                    text = after[si]
                    assert tokens.findall(text) == tokens.findall(original_strings[si])
                    if not text:
                        continue
                    counters[kind] += 1
                    if kind == 'body':
                        lines = text.split('\n')
                        row_counts[len(lines)] += 1
                        assert len(lines) <= 4
                        for line in lines:
                            assert line.strip() and line[0] not in '，。！？；：、）》」』】〕〉］｝,.!?;:)]}'
                            w = width(line)
                            assert w <= 1270, (sid, si, line, w)
                            assert width(line, False) <= 1270
                            max_width = max(max_width, w)
                    elif kind == 'choice':
                        assert '\n' not in text and width(text) * (48 / 56) <= 858
                    else:
                        assert width(text) <= 676
            counters['selected_scripts'] += 1
        assert counters['selected_scripts'] == 342 and counters['body'] == 72105 and (counters['choice'] == 1038)
        ui_fields = 0
        for filename, actual in payload.items():
            source = ROOT / 'original_ui_romfs/Archive' / filename
            if not source.exists():
                continue
            old = source.read_bytes()
            am, bm = ({m[0]: m for m in B.members(old)}, {m[0]: m for m in B.members(actual)})
            assert am.keys() == bm.keys()
            for name, member in am.items():
                a, b = (B.unpack(old, member), B.unpack(actual, bm[name]))
                if not name.endswith('.lyt'):
                    assert a == b
                    continue
                inverse = bytearray(b)
                af, bf = ({n: (off, raw) for n, off, raw in sarc_members(a)}, {n: (off, raw) for n, off, raw in sarc_members(b)})
                assert af.keys() == bf.keys()
                for path, (off, raw) in af.items():
                    new_off, new_raw = bf[path]
                    assert off == new_off and len(raw) == len(new_raw)
                    if not path.endswith('.bflyt'):
                        assert raw == new_raw
                        continue
                    old_rows, new_rows = (list(flyt_text(raw)), list(flyt_text(new_raw)))
                    for x, y in zip(old_rows, new_rows):
                        source_text = x['original'].rstrip()
                        if source_text not in UI_TRANSLATIONS:
                            assert x == y
                            continue
                        assert y['original'] == UI_TRANSLATIONS[source_text]
                        assert width(y['original']) * x['font_width_height'][0] / 56 <= x['pane_width_height'][0]
                        begin = off + x['section_offset']
                        inverse[begin + 86:begin + 88] = a[begin + 86:begin + 88]
                        st = begin + x['text_offset']
                        inverse[st:st + x['text_bytes']] = a[st:st + x['text_bytes']]
                        ui_fields += 1
                assert bytes(inverse) == a
        assert ui_fields == 19
        new_lua = payload['lua.nxonnx32.bea']
        source_lua = (ROOT / 'text_revision_v1/lua.nxonnx32.bea').read_bytes()
        old_lm, new_lm = [{m[0]: m for m in B.members(d)} for d in (source_lua, new_lua)]
        for name in old_lm:
            old_raw, new_raw = (B.unpack(source_lua, old_lm[name]), B.unpack(new_lua, new_lm[name]))
            if name != 'lua/dialog.lua':
                assert old_raw == new_raw
                continue
            a, b = (lua52.parse(old_raw[20:]), lua52.parse(new_raw[20:]))
            assert old_raw[:20] == new_raw[:20]
            assert b['consts'][:len(a['consts'])] == a['consts']
            assert a['protos'] == b['protos']
            start, added = (326, 45)
            assert len(b['code']) == len(a['code']) + added
            for pc, word in enumerate(a['code']):
                new_pc = pc + (added if pc >= start else 0)
                new_word = b['code'][new_pc]
                op, reg, _, _, bx = lua52.decode(word)
                if op in ('JMP', 'FORLOOP', 'FORPREP', 'TFORLOOP'):
                    target = new_pc + 1 + lua52.decode(new_word)[4] - 131071
                    assert not start < target < start + added
                    target -= added if target >= start + added else 0
                    assert target == pc + 1 + bx - 131071
                else:
                    assert word == new_word
            for _, proto in lua52.walk(b):
                for value in proto['consts']:
                    if isinstance(value, str) and any(('一' <= c <= '鿿' for c in value)) and (not value.startswith('^')):
                        required.update((c for c in value if ord(c) >= 32))
        loc = payload['static~localize.bin.nxonnx32.bea']
        old_loc = (BASE / 'static~localize.bin.nxonnx32.bea').read_bytes()
        lm, = B.members(loc)
        olm, = B.members(old_loc)
        ss, old_ss = (B.bin_strings(B.unpack(loc, lm)), B.bin_strings(B.unpack(old_loc, olm)))
        stride = (len(ss) - 1) // 3
        static_changes = 0
        for i, (before, after) in enumerate(zip(old_ss, ss)):
            if before != after:
                assert after.replace('\n', '') == before
                assert stride + 1 <= i <= stride * 2 and ss[i - stride] in STATIC_WRAPS
                assert re.findall('#s\\d', before) == re.findall('#s\\d', after)
                static_changes += 1
            if stride + 1 <= i <= stride * 2:
                required.update((c for c in after if ord(c) >= 32))
        assert static_changes == 5
        assert ss[ss.index('NAMEENTRY_FIRSTNAME') + stride] == '夏美'
        assert ss[ss.index('NAMEENTRY_LASTNAME') + stride] == '立花'
        assert payload['static~script.bin.nxonnx32.jaJP.bea'] == (BASE / 'static~script.bin.nxonnx32.jaJP.bea').read_bytes()
        for text in ROLE_NAMES.values():
            width(text)
        missing = sorted((c for c in required if c not in metrics))
        blank = sorted((c for c in required if c in metrics and (not metrics[c]['bbox']) and (not c.isspace())))
        assert not missing and (not blank), (missing, blank)
        scratch = ROOT / 'isolated_manual_overlay_restore'
        assert not scratch.exists()
        original_tree, test_tree = (scratch / 'backup', scratch / 'game')
        original_tree.mkdir(parents=True)
        test_tree.mkdir()
        for filename, data in payload.items():
            source = ROOT / 'original_romfs/Archive' / filename
            if not source.exists():
                source = ROOT / 'original_ui_romfs/Archive' / filename
            backup, test = (original_tree / filename, test_tree / filename)
            shutil.copyfile(source, backup)
            shutil.copyfile(backup, test)
            test.write_bytes(data)
            assert hashlib.sha256(test.read_bytes()).hexdigest() == hashlib.sha256(data).hexdigest()
            shutil.copyfile(backup, test)
            assert hashlib.sha256(test.read_bytes()).hexdigest() == hashlib.sha256(source.read_bytes()).hexdigest()
    assert len(word_changes) == 42
    assert sum(row_counts.values()) == 72105
    audit = {'status': 'PASS', 'archive': identity(archive), 'zip_members': total_zip_members, 'payload_files': 13, 'script_counts': dict(counters), 'body_rows_after_wrap': dict(row_counts), 'soft_lf_only_wording_inverse': 'PASS', 'script_append_index_only_inverse': 'PASS', 'dynamic_name_macro_positions': 'PASS_against_original_order_and_counts', 'native_command_and_label_identity': 'PASS', 'maximum_body_line_width_stress': max_width, 'native_body_width': 1270, 'stress_name_characters_per_slot': 5, 'ui_supplement_fields': ui_fields, 'ui_only_text_inverse': 'PASS', 'images_unchanged': True, 'lua_old_instructions_and_branches_inverse': 'PASS', 'dynamic_role_display_names': 6, 'static_dialog_soft_wrap_fields': static_changes, 'native_character_lookup_and_ExeFS_unchanged': True, 'font_mappings': len(metrics), 'font_required_display_characters_checked': len(required), 'preserved_nonprinting_format_characters': sorted(nonprinting_format_characters), 'corrected_body_wording_fields': len(word_changes), 'missing_glyphs': missing, 'blank_required_glyphs': blank, 'approved_sample_native_pixels': 'PASS', 'isolated_manual_overlay_and_restore': 'PASS', 'runtime_tested': False}
    save(REPORT / '最终补丁独立回读核验.json', audit)
    pending.update({'verification_pending': False, 'verification_status': 'PASS'})
    save(REPORT / '成品待核验.json', pending)
    state = json.loads((REPORT / '当前阶段.json').read_text('utf-8'))
    state.update({'updated_at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'), 'phase': 'release_static_verified_awaiting_user_runtime', 'static_verification': 'PASS', 'release_sha256': pending['sha256'], 'runtime_tested': False})
    save(REPORT / '当前阶段.json', state)
    progress(_ptp_config.value('text_data_26a1a45173'))
    print(json.dumps(audit, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
