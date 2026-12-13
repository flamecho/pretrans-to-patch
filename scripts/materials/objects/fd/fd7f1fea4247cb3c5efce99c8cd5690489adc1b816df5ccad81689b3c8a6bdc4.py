"""Run the two native memo loaders on packaged entries in an isolated ARM64 CPU."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import struct
from unicorn import UC_HOOK_CODE
from unicorn.arm64_const import UC_ARM64_REG_LR, UC_ARM64_REG_PC, UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2
from build_bws_patch import CPK
from mouju_memo import TABLES
from repair_mouju_display import WORK, save
from verify_mouju_display import FontCPU
LIBC = (2352704, 2352784, 2352896, 2352912)

def cstr(cpu, address, limit=3456):
    return bytes(cpu.mem_read(address, limit)).split(b'\x00', 1)[0]

def libc(machine, address, size, _):
    target = machine.reg_read(UC_ARM64_REG_X0)
    source = machine.reg_read(UC_ARM64_REG_X1)
    if address == 2352896:
        result = len(cstr(machine, target))
    else:
        payload = cstr(machine, source, 160)
        if address == 2352912:
            target += len(cstr(machine, target))
        if address == 2352784 and b'%' in payload:
            assert payload == b'#Pos[0,%d]', payload
            payload %= machine.reg_read(UC_ARM64_REG_X2)
        machine.mem_write(target, payload + b'\x00')
        result = len(payload) if address == 2352784 else target
    machine.reg_write(UC_ARM64_REG_X0, result)
    machine.reg_write(UC_ARM64_REG_PC, machine.reg_read(UC_ARM64_REG_LR))

def verify_native(image, archive, titles, details):
    flower = archive == 'GAME_01.cpk'
    _, _, title_stride, detail_stride, _ = TABLES[archive]
    term_count, = struct.unpack_from('<I', titles)
    line_count, = struct.unpack_from('<I', details)
    cpu = FontCPU(image)
    machine = cpu.machine
    runtime_titles = cpu.state + 4096
    runtime_state = cpu.state + 2048
    runtime_detail = 16450172 if flower else cpu.state + 65536
    if flower:
        machine.mem_map(16449536, 655360)
    for address in LIBC:
        machine.hook_add(UC_HOOK_CODE, libc, begin=address, end=address)

    def flag_lookup(machine, address, size, _):
        key = cstr(machine, machine.reg_read(UC_ARM64_REG_X0), 36).decode('ascii')
        assert key.startswith('memo') and key[4:].isdigit()
        machine.reg_write(UC_ARM64_REG_X0, int(key[4:]))
        machine.reg_write(UC_ARM64_REG_PC, machine.reg_read(UC_ARM64_REG_LR))
    machine.hook_add(UC_HOOK_CODE, flag_lookup, begin=569184, end=569184)
    if flower:
        pointers = {3194408: runtime_state, 3194416: runtime_titles}
        title_entry, detail_entry = (815504, 815040)
        term_stride, name_offset = (200, 160)
        title_count_offset, detail_count_offset, reference_offset = (24, 26, 156)
    else:
        pointers = {3190104: runtime_state, 3190096: runtime_titles, 3190112: runtime_detail}
        title_entry, detail_entry = (334208, 333808)
        term_stride, name_offset = (144, 102)
        title_count_offset, detail_count_offset, reference_offset = (26, 28, 100)
    for address, pointer in pointers.items():
        machine.mem_write(address, struct.pack('<Q', pointer))
    machine.mem_write(cpu.raw, titles)
    cpu.call(title_entry, term_count, cpu.raw)
    assert int.from_bytes(machine.mem_read(runtime_state + title_count_offset, 2), 'little') == term_count
    lines_by_term = {}
    for start in range(8, len(details), detail_stride):
        term, category, continuation = struct.unpack_from('<3H', details, start)
        lines = lines_by_term.setdefault(term, [])
        assert category == 1 and continuation == int(bool(lines))
        lines.append(details[start + 6:start + 78].split(b'\x00', 1)[0])
    machine.mem_write(cpu.raw, details)
    cpu.call(detail_entry, line_count, cpu.raw)
    assert int.from_bytes(machine.mem_read(runtime_state + detail_count_offset, 2), 'little') == term_count
    for index in range(term_count):
        term = 601 + index
        record = runtime_titles + index * term_stride
        start = 8 + index * title_stride
        name = titles[start + title_stride - 80:start + title_stride - 40].split(b'\x00', 1)[0]
        assert int.from_bytes(machine.mem_read(record, 4), 'little') == term
        assert int.from_bytes(machine.mem_read(record + 8, 2), 'little') == index + 1
        assert cstr(machine, record + 18, title_stride // 2) == name == cstr(machine, record + name_offset, 40)
        assert int.from_bytes(machine.mem_read(record + reference_offset, 2), 'little') == index + 1
        base = runtime_detail + (index + 1) * (3456 if flower else 686)
        lines = lines_by_term[term]
        if flower:
            expected = lines[0] + b''.join((b'#n#Pos[0,%d]' % (line * 34) + text for line, text in enumerate(lines[1:], 1)))
            assert cstr(machine, base) == expected
        else:
            assert int.from_bytes(machine.mem_read(base + 684, 2), 'little') == len(lines)
            assert [cstr(machine, base + line * 76, 76) for line in range(len(lines))] == lines
    return {'title_loader': hex(title_entry), 'detail_loader': hex(detail_entry), 'entry_count': term_count, 'native_detail_rows': line_count, 'flag_key_ids_and_text_verified': True, 'runtime_tested': False}

def main():
    from build_mouju_memo_reflow import OUT, read_member
    image = (WORK / 'main.flat').read_bytes()
    report = {}
    for archive, (titles, details, _, _, _) in TABLES.items():
        cpk = CPK(str(OUT / 'readback' / archive))
        try:
            report[archive] = verify_native(image, archive, read_member(cpk, titles), read_member(cpk, details))
        finally:
            cpk.f.close()
    save(OUT / 'native_memo_verification.json', report)
    print(report, flush=True)
if __name__ == '__main__':
    main()
