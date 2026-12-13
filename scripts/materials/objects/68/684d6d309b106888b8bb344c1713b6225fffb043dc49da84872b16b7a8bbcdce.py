"""Read staged or packaged bytes independently; assert all intended changes close."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
import collections
import json
import re
import struct
import zipfile
from pathlib import Path
import numpy as np
from build_ui_plan import DISPLAY_SUBSTITUTIONS, NORMALIZE
from make_font_preview import SAMPLE
from native_font import NativeFont
from native_layout_guard import sarc_contracts
from native_bea_stream_guard import stream_contracts
from patch_codecs import bin_strings, decode, members, parse, sarc, scb, unpack, walk
from preview_intake import layout
from project_io import WORK, save_json, sha
from wrap_text import Metrics, NO_START

def check_script(source, patched, records):
    old_s, old_c, old_labels = scb(source)
    new_s, new_c, new_labels = scb(patched)
    assert new_s[:len(old_s)] == old_s
    assert old_labels == new_labels and len(old_c) == len(new_c)
    selectors = {}
    for r in records:
        j = 0 if r['kind'] == 'text' else r['slot'] * 3
        selectors[r['text_offset'], j] = (r['source_body'], r['wrapped_body'])
        if r['kind'] == 'text':
            selectors[r['name_offset'], 0] = (r['source_name'], r['translation_name'])
        assert r['wrapped_body'].replace('\n', '') == r['translation_body']
        for macro in ('#NAME[1]', '#NAME[2]'):
            assert r['wrapped_body'].count(macro) == r['source_body'].count(macro)
            assert r['translation_name'].count(macro) == r['source_name'].count(macro)
    found, voice_commands, non_display_args = (set(), 0, 0)
    for (off, op, args), (noff, nop, nargs) in zip(old_c, new_c):
        assert (off, op, len(args)) == (noff, nop, len(nargs))
        voice_commands += op == 5
        for j, (a, b) in enumerate(zip(args, nargs)):
            if (off, j) in selectors:
                source_string, target = selectors[off, j]
                assert op in (11, 12, 19)
                assert old_s[a] == source_string and new_s[b] == target
                found.add((off, j))
            else:
                assert a == b
                non_display_args += 1
    assert found == selectors.keys()
    a, al, n, nl, *_ = struct.unpack_from('<8I', source, 8)
    assert source[n:n + nl] == patched[n:n + nl]
    return (voice_commands, non_display_args)

def check_lua(original, patched, filename, ui_rows):
    if filename == 'lua/nameentry.lua':
        assert not ui_rows
        target = parse(patched[20:])['protos'][4]
        assert len(target['protos']) == 1
        tag = target['protos'][0]['source']
        if tag == '@chs_nameentry_font_policy_v014':
            from nameentry_font_policy_v014 import verify_structure
        elif tag == '@chs_nameentry_unicode':
            from nameentry_unicode_fix import verify_structure
        else:
            raise ValueError(f'Unrecognized name-entry helper: {tag}')
        return verify_structure(original, patched)
    before, after = (parse(original[20:]), parse(patched[20:]))
    op, np_ = (dict(walk(before)), dict(walk(after)))
    assert op.keys() == np_.keys()
    changes = {(r['proto'], r['constant_index']): r for r in ui_rows}
    for path, a in op.items():
        b = np_[path]
        for i, value in enumerate(a['consts']):
            if (path, i) in changes:
                row = changes[path, i]
                assert value == row['source'] and b['consts'][i] == row['target']
            else:
                assert value == b['consts'][i]
        specs = NORMALIZE.get(filename, {}).get(path, [])
        injections = {pc: len(DISPLAY_SUBSTITUTIONS) * 5 for pc, _, _ in specs}
        index = lambda pc: pc + sum((n for x, n in injections.items() if x < pc))
        assert len(b['code']) == len(a['code']) + sum(injections.values())
        fixed_return = {pc for pc, _, outer in specs if outer is not None}
        fixed_outer = {pc + 1: outer for pc, _, outer in specs if outer is not None}
        for pc, word in enumerate(a['code']):
            actual = b['code'][index(pc)]
            kind, ra, rb, rc, bx = decode(word)
            nk, na, nb, nc, nx = decode(actual)
            assert kind == nk and ra == na
            if kind in ('JMP', 'FORLOOP', 'FORPREP', 'TFORLOOP'):
                target = pc + 1 + bx - 131071
                assert index(pc) + 1 + nx - 131071 == index(target)
            elif pc in fixed_return:
                assert kind == 'CALL' and rb == nb and (rc == 0) and (nc == 2)
            elif pc in fixed_outer:
                assert kind == 'CALL' and rb == 0 and (nb == fixed_outer[pc]) and (rc == nc)
            else:
                assert word == actual, (filename, path, pc)
        assert a['upvalues'] == b['upvalues'] and a['upnames'] == b['upnames']
        assert a['params'] == b['params'] and a['vararg'] == b['vararg']
        if not specs:
            assert a['stack'] == b['stack'] and a['locals'] == b['locals'] and (a['lines'] == b['lines'])
        else:
            assert b['locals'] == [(s, index(x), index(y)) for s, x, y in a['locals']]
            assert len(b['lines']) in (0, len(b['code']))
    return len(op)

def verify(read, paths, audit_path=None):
    audit = json.loads((audit_path or WORK / 'analysis/build_audit.json').read_text(encoding='utf-8'))
    ui_plan = json.loads((WORK / 'analysis/ui_plan/plan.json').read_text(encoding='utf-8'))
    rows = [json.loads(s) for s in (WORK / 'analysis/layout/wrapped_final.jsonl').open(encoding='utf-8')]
    by_script = collections.defaultdict(list)
    for r in rows:
        by_script[r['script']].append(r)
    script_info = {(s['archive'], s['member']): s for s in audit['scripts']}
    ui = collections.defaultdict(list)
    for r in ui_plan['translations']:
        ui[r['archive'], r['member']].append(r)
    expected_paths = {r['path'] for r in audit['resources']}
    assert {p for p in paths if p.startswith('atmosphere/')} == expected_paths
    assert all((re.fullmatch('atmosphere/contents/010068300E08(?:E000|F00[123])/romfs/Archive/[^/]+\\.bea', p) for p in expected_paths))
    preserved, changed, scripts_checked, voice, other_args, lua_protos, ui_positions = (0, 0, 0, 0, 0, 0, 0)
    font = None
    font_revision_check = None
    for r in audit['resources']:
        filename = r['path'].rsplit('/', 1)[1]
        data = read(r['path'])
        assert len(data) == r['bytes'] and sha(data) == r['sha256']
        source = WORK / ('original/dlc/romfs/Archive' if '/010068300E08F' in r['path'] else 'original/effective/romfs/Archive') / filename
        old = source.read_bytes()
        assert sha(old) == r['source_sha256'] and old != data
        assert not stream_contracts(old)['issues'], filename
        assert not stream_contracts(data)['issues'], filename
        om, nm = ({m[0]: m for m in members(old)}, {m[0]: m for m in members(data)})
        assert om.keys() == nm.keys()
        for name, m in om.items():
            a, b = (unpack(old, m), unpack(data, nm[name]))
            if a == b:
                current = nm[name]
                assert m[:3] == current[:3] and m[4] == current[4]
                assert old[m[3]:m[3] + m[1]] == data[current[3]:current[3] + current[1]]
                preserved += 1
                for row in ui[filename, name]:
                    assert row['source'] == row['target']
                    ui_positions += 1
                continue
            changed += 1
            if (filename, name) in script_info:
                sid = script_info[filename, name]['id']
                v, c = check_script(a, b, by_script[sid])
                voice += v
                other_args += c
                scripts_checked += 1
            elif name == 'font/main.bffnt':
                font = NativeFont(b)
                if audit.get('font_revision'):
                    from horizontal_weight_contract import check_font
                    font_revision_check = check_font(b, audit['font_revision'])
                else:
                    assert sha(b) == json.loads((WORK / 'build/font/audit.json').read_text(encoding='utf-8'))['sha256']
            elif b[:4] == b'SARC':
                assert not sarc_contracts(a, filename)['issues']
                assert not sarc_contracts(b, filename)['issues']
                oa, na = (dict(sarc(a)), dict(sarc(b)))
                assert oa.keys() == na.keys()
                selectors = collections.defaultdict(dict)
                for row in ui[filename, name]:
                    selectors[row['nested']][row['section_offset']] = row
                for nested, original in oa.items():
                    if nested not in selectors:
                        assert original == na[nested]
                        continue
                    x, y = (layout(original), layout(na[nested]))
                    assert x['fonts'] == y['fonts'] and len(x['text_panes']) == len(y['text_panes'])
                    for aa, bb in zip(x['text_panes'], y['text_panes']):
                        row = selectors[nested].get(aa['section_offset'])
                        if row:
                            assert aa['text'] == row['source'] and bb['text'] == row['target']
                            ui_positions += 1
                        else:
                            assert aa['text'] == bb['text']
                        assert bb['buffer_bytes'] >= aa['buffer_bytes']
                        assert {k: v for k, v in aa.items() if k not in ('section_offset', 'buffer_bytes', 'text')} == {k: v for k, v in bb.items() if k not in ('section_offset', 'buffer_bytes', 'text')}
            elif b[:4] == b'BIN_':
                x, y = (bin_strings(a), bin_strings(b))
                assert len(x) == len(y)
                selectors = {row['string_index']: row for row in ui[filename, name]}
                table = struct.unpack_from('<I', a, 20)[0]
                assert a[:table] == b[:table]
                for i, (aa, bb) in enumerate(zip(x, y)):
                    if i in selectors:
                        row = selectors[i]
                        assert aa == row['source'] and bb == row['target']
                        ui_positions += 1
                    else:
                        assert aa == bb
            elif b[:4] == b'BZLA':
                assert a[:38] == b[:38]
                lua_protos += check_lua(a, b, name, ui[filename, name])
                ui_positions += len(ui[filename, name])
            else:
                raise ValueError(f'Unclassified changed member {filename}/{name}')
    assert ui_positions == len(ui_plan['translations']), ui_positions
    assert scripts_checked == 262 and font is not None
    if audit.get('font_revision'):
        assert font_revision_check and font_revision_check['passed']
        sample_count = font_revision_check['approved_sample_glyphs_equal']
    else:
        approved = NativeFont((WORK / 'preview/font_v2_A_outline/candidate_A_outline_sample_only.bffnt').read_bytes())
        for c in SAMPLE:
            assert font.glyph(c).tobytes() == approved.glyph(c).tobytes()
            assert font.metrics[font.cmap[c]] == approved.metrics[approved.cmap[c]]
        sample_count = len(SAMPLE)
    metrics = Metrics(font)
    max_width, required, maximum_lines = (0, set(), 0)
    for row in rows:
        required.update(row['translation_name'] + row['wrapped_body'])
        assert '�' not in row['wrapped_body'] and (not re.search('[ぁ-ゖァ-ヺ]', row['wrapped_body']))
        parts = row['wrapped_body'].split('\n')
        maximum_lines = max(maximum_lines, len(parts))
        if row['kind'] == 'text':
            for s in parts:
                width = metrics.width(s)
                assert width <= 1270
                max_width = max(width, max_width)
            assert metrics.width(row['translation_name']) <= 676
        else:
            assert len(parts) == 1 and metrics.width(parts[0], scale=48 / 56) <= 858
        assert all((s and s[0] not in NO_START for s in parts[1:]))
    for row in ui_plan['translations']:
        required.update(row['target'])
    required.discard('\n')
    required.discard('\r')
    assert not required - font.cmap.keys()
    result = {'passed': True, 'resources': len(audit['resources']), 'scripts': scripts_checked, 'text_rows': len(rows), 'preserved_compressed_members': preserved, 'changed_members': changed, 'voice_related_opcode5_commands_preserved': voice, 'non_display_operands_preserved': other_args, 'branch_and_click_boundaries_equal': True, 'ui_selectors': len(ui_plan['translations']), 'changed_lua_prototypes_checked': lua_protos, 'flattened_wording_equal': True, 'font_mappings': len(font.cmap), 'required_characters': len(required), 'missing_glyphs': [], 'approved_sample_glyphs_equal': sample_count, 'max_message_lines': maximum_lines, 'max_message_line_width_five_character_names': max_width, 'native_bea_directory_stream_order_checked': True, 'runtime_tested': False}
    if font_revision_check:
        result['font_revision_verification'] = font_revision_check
    return result

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--zip')
    parser.add_argument('--stage', type=Path)
    parser.add_argument('--audit', type=Path)
    parser.add_argument('--result', type=Path)
    args = parser.parse_args()
    if args.zip:
        with zipfile.ZipFile(args.zip) as z:
            assert len(z.namelist()) == len(set(z.namelist())) and z.testzip() is None
            checksums = {}
            for line in z.read('SHA256SUMS.txt').decode('utf-8').splitlines():
                digest, name = line.split('  ', 1)
                assert name not in checksums and sha(z.read(name)) == digest
                checksums[name] = digest
            assert set(checksums) == set(z.namelist()) - {'SHA256SUMS.txt'}
            result = verify(z.read, z.namelist(), args.audit)
            result.update(zip_crc=True, zip_duplicate_paths=False, all_zip_members_hash_verified=True)
        result['zip'] = args.zip
        save_json(args.result or WORK / 'analysis/release_readback.json', result)
    else:
        root = args.stage or WORK / 'build/stage'
        result = verify(lambda name: (root / name).read_bytes(), [p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()], args.audit)
        save_json(args.result or WORK / 'analysis/stage_verification.json', result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
