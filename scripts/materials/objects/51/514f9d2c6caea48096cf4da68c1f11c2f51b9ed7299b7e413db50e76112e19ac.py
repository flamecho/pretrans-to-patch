"""Positive/negative native-structure checks and exact v010 -> v011 scope guard."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_9da5457026 as _ptp_config
import argparse
import collections
import json
import struct
import zipfile
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_SP, UC_ARM64_REG_X27, UC_ARM64_REG_X28
from native_layout_guard import sarc_contracts
from patch_codecs import members, sarc, unpack
from project_io import WORK, REPORT, progress, save_json, sha

def cpu_fields():
    """Execute only this title's 13-instruction scalar field reader, no game."""
    binary = (WORK / 'analysis/native/main.flat.bin').read_bytes()
    engine = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    engine.mem_map(8065024, 4096)
    engine.mem_write(8065024, binary[8065024:8069120])
    engine.mem_map(268435456, 4096)
    engine.mem_map(536870912, 4096)
    sp = 536871168
    evidence = []
    for label, capacity, length in [('retail_menu', 10, 10), ('v010_menu', 6, 10), ('corrected_menu', 10, 6)]:
        resource = bytearray(164)
        struct.pack_into('<HH', resource, 84, capacity, length)
        engine.mem_write(268435456, bytes(resource))
        engine.reg_write(UC_ARM64_REG_X27, 268435456)
        engine.reg_write(UC_ARM64_REG_X28, 268435456)
        engine.reg_write(UC_ARM64_REG_SP, sp)
        engine.emu_start(8068936, 8068988, count=64)
        cap_units = struct.unpack('<Q', engine.mem_read(sp + 56, 8))[0]
        text_units = struct.unpack('<I', engine.mem_read(sp + 44, 4))[0]
        assert (cap_units, text_units) == (capacity // 2, length // 2)
        evidence.append({'case': label, 'input_fields': [capacity, length], 'native_units': [cap_units, text_units], 'native_capacity_less_than_text': cap_units < text_units})
    return {'entry': '0x7b1f48', 'exit': '0x7b1f7c', 'code_sha256': sha(binary[8068936:8068988]), 'method': 'isolated AArch64 scalar resource-field reader under Unicorn; no game/SDK/GPU initialized', 'cases': evidence, 'runtime_tested': False}

def text_count_diff_only(old, new):
    assert len(old) == len(new)
    a, b = (bytearray(old), bytearray(new))
    pos = struct.unpack_from('<H', old, 6)[0]
    changes = []
    for _ in range(struct.unpack_from('<H', old, 16)[0]):
        tag, n = struct.unpack_from('<4sI', old, pos)
        assert new[pos:pos + 8] == old[pos:pos + 8]
        if tag == b'txt1':
            prior = struct.unpack_from('<HH', old, pos + 84)
            current = struct.unpack_from('<HH', new, pos + 84)
            if prior != current:
                changes.append({'offset': pos, 'before': prior, 'after': current})
            a[pos + 84:pos + 88] = b[pos + 84:pos + 88] = b'\x00' * 4
        pos += n
    assert a == b, 'Non-length bytes changed inside an existing translated layout'
    return changes

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--compare-current', action='store_true')
    args = parser.parse_args()
    old_record = json.loads((WORK / 'analysis/black_screen_v010/release_v010.json').read_text(encoding='utf-8'))
    assert sha(__import__('pathlib').Path(old_record['path']).read_bytes()) == old_record['sha256']
    previous_errors, source_errors, new_errors, changed_panes, changed_archives = ([], [], [], [], [])
    textures_before, textures_after, raw_members_preserved, layouts = (0, 0, 0, 0)
    with zipfile.ZipFile(old_record['path']) as z:
        manifest = json.loads(z.read('发布清单.json'))
        for record in manifest['resources']:
            prior = z.read(record['path'])
            filename = record['path'].rsplit('/', 1)[1]
            baseline = WORK / ('original/dlc/romfs/Archive' if '/010068300E08F' in record['path'] else 'original/effective/romfs/Archive') / filename
            source = baseline.read_bytes()
            prior_members = {m[0]: unpack(prior, m) for m in members(prior)}
            original_members = {m[0]: unpack(source, m) for m in members(source)}
            if args.compare_current:
                current = (WORK / 'build/stage' / record['path']).read_bytes()
                now = {m[0]: unpack(current, m) for m in members(current)}
                assert now.keys() == prior_members.keys()
                if current != prior:
                    changed_archives.append(filename)
            for name, data in prior_members.items():
                if data[:4] != b'SARC':
                    if args.compare_current:
                        assert now[name] == data, (filename, name, 'font/script/Lua/table bytes changed')
                        raw_members_preserved += 1
                    continue
                a = sarc_contracts(original_members[name], filename)
                b = sarc_contracts(data, filename)
                source_errors.extend(a['issues'])
                previous_errors.extend(b['issues'])
                textures_before += len(b['textures'])
                layouts += 1
                if not args.compare_current:
                    continue
                c = sarc_contracts(now[name], filename)
                textures_after += len(c['textures'])
                new_errors.extend(c['issues'])
                old_nested, new_nested = (dict(sarc(data)), dict(sarc(now[name])))
                assert old_nested.keys() == new_nested.keys()
                for nested, body in old_nested.items():
                    target = new_nested[nested]
                    if body[:4] == b'FLYT':
                        changed_panes.extend(({'archive': filename, 'layout': nested, **row} for row in text_count_diff_only(body, target)))
                    else:
                        assert target == body, (filename, nested, 'texture/animation changed')
                        raw_members_preserved += 1
    counts = collections.Counter((r['reason'] for r in previous_errors))
    assert not source_errors
    assert counts['BNTX_declared_alignment_violated'] == 13
    assert counts['capacity_less_than_declared_text'] == 104
    assert counts['declared_text_bytes_do_not_match_actual_utf16'] == 104
    if args.compare_current:
        assert not new_errors and len(changed_panes) == 104
        assert textures_after == textures_before == 14
        assert len(changed_archives) == 14
    evidence = {'retail_positive_control_issues': 0, 'v010_negative_control_issue_counts': dict(counts), 'scalar_native_field_reader': cpu_fields(), 'scene_archives_checked': layouts, 'revised_candidate_checked': args.compare_current, 'revised_issues': new_errors, 'changed_archives': changed_archives, 'changed_text_count_fields': changed_panes, 'unchanged_raw_members_proven': raw_members_preserved, 'font_scenario_lua_tables_textures_animations_equal_to_v010': args.compare_current, 'runtime_tested': False}
    path = WORK / ('analysis/bootfix_v011/scope_and_negative_controls.json' if args.compare_current else 'analysis/black_screen_v010/negative_control_audit.json')
    save_json(path, evidence)
    (REPORT / '黑屏排查').mkdir(exist_ok=True)
    save_json(REPORT / '黑屏排查' / path.name, evidence)
    progress(('v0.1.1修订校验通过：14个界面包的纹理对齐和104个txt1长度字段已修正；字体/剧本/Lua/表格/纹理/动画内容与v0.1.0完全相等。' if args.compare_current else _ptp_config.value('text_data_3654313812')) + ' 这不等于运行启动通过。')
    print(json.dumps({k: v for k, v in evidence.items() if k not in ('changed_text_count_fields', 'scalar_native_field_reader')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
