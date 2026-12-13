"""Freeze actual current-build shrink branches, Text slots and name limits."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import json
import struct
import sys
import zipfile
from continue_intake import W, ROOT, PATCH, PREFIX, save, progress
from native_probe import Probe
sys.path.insert(0, _ptp_config.value('input_9714262b63'))
from _lib.ips32_patch import parse_ips32, apply_ips32

def main():
    p = Probe()
    text = next((t for t in p.types if t['name'] == 'Text' and t['namespace'] == 'UnityEngine.UI'))
    start, _ = p.pairs[19]
    v = struct.unpack_from('<22I', p.md, start + text['index'] * 88)
    base, _ = p.pairs[17]
    slots = []
    for i in range(76, 84):
        raw = struct.unpack_from('<I', p.md, base + (v[14] + i) * 4)[0]
        index = (raw & 536870911) >> 1
        assert raw >> 29 == 3
        slots.append(dict(slot=i, raw=hex(raw), decoded=index, method=p.methods[index]))
    assert next((r for r in slots if r['slot'] == 79))['method']['name'] == 'get_preferredWidth'
    save(W / 'text_virtual_width_slots.json', slots)
    talk = next((m for m in p.methods if m['type'].startswith('<talkRun>') and m['name'] == 'MoveNext'))
    focus = [m for m in p.methods if m == talk or (m['type'] == 'AdvRun' and m['name'] in {'SnrAdd', 'analySnr', '.cctor'}) or (m['type'] == 'PrologueMain' and m['name'] in {'GivenName', 'LastName', 'PetName', 'Start', '.ctor'})]
    (W / 'native_text_and_defaults_trace.txt').write_text(p.dump(focus), 'utf8')
    with zipfile.ZipFile(PATCH) as z:
        names = [n for n in z.namelist() if n.endswith('.ips')]
        assert len(names) == 1
        name = names[0]
        assert name.endswith('/' + p.build_id + '.ips')
        records = parse_ips32(z.read(name))
        assert len(records) == 2
        patched = apply_ips32(p.mem, records, source_offset_bias=256)
        changes = []
        for r in records:
            va = r.offset - 256
            assert talk['rva'] <= va < talk['rva'] + len(p.body(talk))
            before = next(p.dis.disasm(p.mem[va:va + 4], va))
            after = next(p.dis.disasm(patched[va:va + 4], va))
            assert before.mnemonic == 'b.le' and after.mnemonic == 'b' and (before.op_str == after.op_str)
            nearby = list(p.dis.disasm(p.mem[va - 24:va + 84], va - 24))
            assert any((i.mnemonic == 'movk' and '#0x4454' in i.op_str for i in nearby))
            assert struct.unpack('<f', struct.pack('<I', 1146388480))[0] == 850.0
            changes.append(dict(ips_offset=r.offset, va=va, original=before.mnemonic + ' ' + before.op_str, patched=after.mnemonic + ' ' + after.op_str, threshold=850.0, method=talk, consumer='Text.get_preferredWidth vtable slot 79; branch skips auto-shrink retaining serialized fontSize'))
    detail = json.loads((W / 'prefab_consumer_details.json').read_text('utf8'))
    limits = [dict(member=r['member'], path_id=r['path_id'], game_object=r['game_object'], limit=r['tree']['m_CharacterLimit']) for r in detail if 'm_CharacterLimit' in r['tree']]
    assert set((r['limit'] for r in limits)) == {0}
    assert struct.unpack_from('<II', p.mem, 43085512) == (5, 9)
    constructor = next((m for m in p.methods if m['type'] == 'PrologueMain' and m['name'] == '.ctor'))
    instructions = [(i.mnemonic, i.op_str) for i in p.dis.disasm(p.body(constructor), constructor['rva'])]
    for item in [('ldr', 'd0, [x8, #0xec8]'), ('mov', 'w8, #0xa'), ('str', 'w8, [x19, #0x40]'), ('str', 'd0, [x19, #0x38]')]:
        assert item in instructions
    callers = []
    for method, offset, limit in [('LastName', 60, 9), ('GivenName', 60, 9), ('PetName', 64, 10)]:
        m = next((m for m in p.methods if m['type'] == 'PrologueMain' and m['name'] == method))
        ins = [(i.mnemonic, i.op_str) for i in p.dis.disasm(p.body(m), m['rva'])]
        assert ('ldr', f'w21, [x19, #{hex(offset)}]') in ins
        assert ('mov', 'w0, w21') in ins
        callers.append(dict(method=m, field_offset=offset, limit=limit))
    save(W / 'native_layout_completion.json', dict(build_id=p.build_id, ips_member=name, changes=changes, name_field_limits=limits, actual_switch_keyboard_limits=callers, body_font=32, body_width=850, shared_log_width=800, choice_inner_width=660, scope='Preserve the already-working current-title two-branch IPS; no addresses borrowed from Adoration.', runtime_tested=False))
    progress(_ptp_config.value('text_data_da966d8044'))
    print('Native closure', p.build_id, [(hex(r['va']), r['patched']) for r in changes])
if __name__ == '__main__':
    main()
