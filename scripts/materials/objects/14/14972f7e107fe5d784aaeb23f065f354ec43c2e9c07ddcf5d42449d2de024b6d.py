"""Current Temptation build evidence; never borrow a sibling's addresses."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_acd9fb83ee as _ptp_config
import json, re, struct, sys, zipfile
from continue_intake import W, PATCH, save, progress
from native_probe import Probe
sys.path.insert(0, _ptp_config.value('input_c64f92ee3d'))
from _lib.ips32_patch import parse_ips32, apply_ips32

def main():
    p = Probe()
    text = next((t for t in p.types if t['name'] == 'Text' and t['namespace'] == 'UnityEngine.UI'))
    off, _ = p.pairs[19]
    v = struct.unpack_from('<22I', p.md, off + 88 * text['index'])
    base, _ = p.pairs[17]
    slots = []
    for slot in range(76, 84):
        raw = struct.unpack_from('<I', p.md, base + (v[14] + slot) * 4)[0]
        index = (raw & 536870911) >> 1
        assert raw >> 29 == 3
        slots.append(dict(slot=slot, method=p.methods[index]))
    assert next((r for r in slots if r['slot'] == 79))['method']['name'] == 'get_preferredWidth'
    save(W / 'text_virtual_width_slots.json', slots)
    talk = next((m for m in p.methods if m['type'].startswith('<talkRun>') and m['name'] == 'MoveNext'))
    focus = [m for m in p.methods if m == talk or (m['type'] == 'AdvRun' and m['name'] in {'SnrAdd', 'analySnr', '.cctor'}) or (m['type'] == 'PrologueMain' and m['name'] in {'GivenName', 'LastName', 'PetName', 'Start', '.ctor'})]
    (W / 'native_text_and_defaults_trace.txt').write_text(p.dump(focus), 'utf8')
    with zipfile.ZipFile(PATCH) as z:
        names = [n for n in z.namelist() if n.endswith('.ips')]
        assert len(names) == 1 and names[0].endswith('/' + p.build_id + '.ips')
        records = parse_ips32(z.read(names[0]))
        assert len(records) == 2
        patched = apply_ips32(p.mem, records, source_offset_bias=256)
        changes = []
        for r in records:
            va = r.offset - 256
            assert talk['rva'] <= va < talk['rva'] + len(p.body(talk))
            a = next(p.dis.disasm(p.mem[va:va + 4], va))
            b = next(p.dis.disasm(patched[va:va + 4], va))
            assert a.mnemonic == 'b.le' and b.mnemonic == 'b' and (a.op_str == b.op_str)
            nearby = list(p.dis.disasm(p.mem[va - 24:va + 120], va - 24))
            assert any((i.mnemonic == 'movk' and '#0x4454' in i.op_str for i in nearby))
            changes.append(dict(ips_offset=r.offset, va=va, original=a.mnemonic + ' ' + a.op_str, patched=b.mnemonic + ' ' + b.op_str, threshold=850.0, method=talk))
    constructor = next((m for m in p.methods if m['type'] == 'PrologueMain' and m['name'] == '.ctor'))
    registers = {}
    constant = None
    for i in p.dis.disasm(p.body(constructor), constructor['rva']):
        match = re.fullmatch('(x\\d+), #(0x[0-9a-f]+)', i.op_str)
        if i.mnemonic == 'adrp' and match:
            registers[match[1]] = int(match[2], 16)
        match = re.fullmatch('d0, \\[(x\\d+), #(0x[0-9a-f]+)\\]', i.op_str)
        if i.mnemonic == 'ldr' and match and (match[1] in registers):
            address = registers[match[1]] + int(match[2], 16)
            values = struct.unpack_from('<II', p.mem, address)
            if values == (5, 9):
                constant = dict(address=address, values=values, instruction=i.address)
    assert constant, 'Reassess current constructor rather than assuming name limits.'
    callers = []
    for name, offset, limit in [('LastName', 60, 9), ('GivenName', 60, 9), ('PetName', 64, 10)]:
        m = next((m for m in p.methods if m['type'] == 'PrologueMain' and m['name'] == name))
        ins = [(i.mnemonic, i.op_str) for i in p.dis.disasm(p.body(m), m['rva'])]
        assert ('ldr', f'w21, [x19, #{hex(offset)}]') in ins
        callers.append(dict(method=m, field_offset=offset, limit=limit))
    save(W / 'native_layout_completion.json', dict(build_id=p.build_id, changes=changes, ips_member=names[0], constructor_constant=constant, actual_switch_keyboard_limits=callers, body_width=850, shared_log_width=800, choice_inner_width=660, input_help_says_five_but_keyboard_argument_is_nine=True, runtime_tested=False))
    progress(_ptp_config.value('text_data_49a4a3a336'))
    print(p.build_id, [(hex(r['va']), r['patched']) for r in changes], constant)
if __name__ == '__main__':
    main()
