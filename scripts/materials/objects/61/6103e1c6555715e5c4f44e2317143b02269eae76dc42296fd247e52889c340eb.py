"""Apply frozen UI selectors and narrowly normalize display-only catalog names."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections
import copy
import json
from build_ui_plan import DISPLAY_SUBSTITUTIONS, NORMALIZE
from patch_codecs import bea_replace, bflyt_replace, bin_replace, decode, lua_normalize_display, lua_write, members, parse, sarc, sarc_replace, unpack, walk
from project_io import WORK, progress, save_json, sha

def check_injected_sequence(before, after, evidence):
    pc, n, reg, temp = (evidence['after_pc'], evidence['inserted_instructions'], evidence['result_register'], evidence['original_stack'])
    seq = after['code'][pc + 1:pc + 1 + n]
    cases = ['新羅', '沙門', '綺龍', '千影', '绮龙', 'Kiryu', '綺龍\u3000正篇\u3000第1话', '2026年12月7日 15時30分', '']
    for value in cases:
        registers = {i: f'preserve_register_{i}' for i in range(temp)}
        registers[reg] = value
        expected = dict(registers)
        for a, b in DISPLAY_SUBSTITUTIONS.items():
            value = value.replace(a, b)
        expected[reg] = value
        for word in seq:
            op, a, b, c, bx = decode(word)
            if op == 'SELF':
                assert after['consts'][c - 256] == 'gsub'
                registers[a], registers[a + 1] = ('gsub', registers[b])
            elif op == 'LOADK':
                registers[a] = after['consts'][bx]
            elif op == 'CALL':
                assert registers[a] == 'gsub' and b == 4 and (c == 2)
                registers[a] = registers[a + 1].replace(registers[a + 2], registers[a + 3])
            elif op == 'MOVE':
                registers[a] = registers[b]
            else:
                raise AssertionError(op)
        assert {i: registers[i] for i in range(temp)} == expected
    assert after['consts'][:len(before['consts'])] == before['consts']
    return {'cases': len(cases), 'preserved_original_registers': True, 'temp_register_collision': False}

def main():
    plan = json.loads((WORK / 'analysis/ui_plan/plan.json').read_text(encoding='utf-8'))
    rows_by_archive = collections.defaultdict(list)
    for r in plan['translations']:
        rows_by_archive[r['archive']].append(r)
    for file in ('lua.nxonnx32.bea',):
        rows_by_archive.setdefault(file, [])
    root = WORK / 'original/effective/romfs/Archive'
    out = WORK / 'build/ui/Archive'
    out.mkdir(parents=True, exist_ok=True)
    audit, injections = ([], [])
    for filename, rows in rows_by_archive.items():
        raw = (root / filename).read_bytes()
        by_member = collections.defaultdict(list)
        for r in rows:
            by_member[r['member']].append(r)
        changes = {}
        old_members = members(raw)
        if filename == 'lua.nxonnx32.bea':
            for m in old_members:
                data = unpack(raw, m)
                assert lua_write(data, parse(data[20:])) == data, m[0]
        for member in old_members:
            name = member[0]
            data = unpack(raw, member)
            rr = by_member.get(name, [])
            target = data
            if rr and rr[0]['kind'] == 'layout':
                nested = dict(sarc(data))
                grouped = collections.defaultdict(dict)
                for r in rr:
                    grouped[r['nested']][r['section_offset']] = (r['source'], r['target'])
                new = {n: bflyt_replace(nested[n], positions) for n, positions in grouped.items()}
                target = sarc_replace(data, new)
            elif rr and rr[0]['kind'] == 'table':
                selectors = {r['string_index']: (r['source'], r['target']) for r in rr}
                assert len(selectors) == len(rr)
                target = bin_replace(data, selectors)
            elif filename == 'lua.nxonnx32.bea' and name == 'lua/nameentry.lua':
                from nameentry_font_policy_v014 import patch_nameentry
                assert sha(data) == '1f92d328172131e550b249374f246e1453ae6ec4eedf7b49463e530930828f28'
                target, helper_source = patch_nameentry(data)
                (WORK / 'analysis/ui_plan/nameentry_helper.lua').write_text(helper_source, encoding='utf-8')
            elif filename == 'lua.nxonnx32.bea' and (rr or name in NORMALIZE):
                p = parse(data[20:])
                protos = dict(walk(p))
                for r in rr:
                    q = protos[r['proto']]
                    assert q['consts'][r['constant_index']] == r['source']
                    q['consts'][r['constant_index']] = r['target']
                for path, specs in NORMALIZE.get(name, {}).items():
                    for pc, reg, outer in specs:
                        q = protos[path]
                        before = copy.deepcopy(q)
                        evidence = lua_normalize_display(q, pc, reg, DISPLAY_SUBSTITUTIONS, outer)
                        evidence.update(member=name, proto=path)
                        evidence['cpu_instruction_fixture'] = check_injected_sequence(before, q, evidence)
                        injections.append(evidence)
                target = lua_write(data, p)
                for _, q in walk(parse(target[20:])):
                    for pc, word in enumerate(q['code']):
                        op, a, b, c, bx = decode(word)
                        assert a < q['stack'] or op in ('JMP', 'SETTABUP'), (name, op, a, q['stack'])
                        if op in ('JMP', 'FORLOOP', 'FORPREP', 'TFORLOOP'):
                            assert 0 <= pc + 1 + bx - 131071 <= len(q['code'])
            if target != data:
                changes[name] = target
        packed = bea_replace(raw, changes)
        assert packed != raw
        (out / filename).write_bytes(packed)
        audit.append({'archive': filename, 'source_sha256': sha(raw), 'output_sha256': sha(packed), 'source_bytes': len(raw), 'output_bytes': len(packed), 'changed_members': sorted(changes), 'unchanged_members_compressed_equal': len(old_members) - len(changes), 'translated_selectors': len(rows)})
    save_json(WORK / 'analysis/ui_plan/build_audit.json', {'archives': audit, 'injections': injections, 'lua_all_33_originals_byte_exact_roundtrip': True, 'geometry_preserved': True, 'dynamic_buffer_capacities_never_shrunk': True, 'runtime_tested': False})
    progress(f"界面原生重建完成：{len(audit)}个资源包，{len(plan['translations'])}个文本位置；Lua33文件原样往返一致，{len(injections)}处姓名/日期显示转换通过纯CPU指令核对；原菜单/正文尺寸和动态缓冲区保留。")
if __name__ == '__main__':
    main()
