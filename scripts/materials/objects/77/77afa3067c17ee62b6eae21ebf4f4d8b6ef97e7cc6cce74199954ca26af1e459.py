"""Execute the actual BWS glossary cache loader and ID finder without a game."""
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter
from pathlib import Path
import struct
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X9, UC_ARM64_REG_X10, UC_ARM64_REG_LR, UC_ARM64_REG_SP, UC_ARM64_REG_PC
from bws_glossary import read
WORK = Path(__file__).resolve().parents[1] / _ptp_config.value('input_1e0c73af71')
CACHE = 18549808
TITLE_STRIDE = 475244
GROUP_STRIDE = 43204
ENTRY_STRIDE = 864

def cstring(cpu, pointer):
    out = bytearray()
    while True:
        chunk = bytes(cpu.mem_read(pointer + len(out), 128))
        at = chunk.find(0)
        if at >= 0:
            out.extend(chunk[:at])
            return bytes(out)
        out.extend(chunk)
        assert len(out) < 4096

def verify(blob, mode):
    rows = read(blob)
    groups = Counter((row['group'] for row in rows))
    assert max(groups.values()) <= 50 and len(rows) <= 150
    native = (WORK / 'main.flat').read_bytes()
    cpu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    cpu.mem_map(0, len(native) + 65535 & ~65535)
    cpu.mem_write(0, native)
    cpu.mem_map(18546688, 1048576)
    cpu.mem_map(268435456, 262144)
    cpu.mem_write(268435456, blob)
    cpu.mem_map(805306368, 131072)
    keys = {row['key']: row['index'] + 1 for row in rows}
    registered = []
    hits = []

    def hook(machine, address, size, userdata):
        if address == 2452192:
            dst = machine.reg_read(UC_ARM64_REG_X0)
            src = machine.reg_read(UC_ARM64_REG_X1)
            value = cstring(machine, src)
            machine.mem_write(dst, value + b'\x00')
            machine.reg_write(UC_ARM64_REG_PC, machine.reg_read(UC_ARM64_REG_LR))
        elif address == 507856:
            key = cstring(machine, machine.reg_read(UC_ARM64_REG_X0)).decode('utf-8')
            assert key in keys
            registered.append(key)
            machine.reg_write(UC_ARM64_REG_X0, keys[key])
            machine.reg_write(UC_ARM64_REG_PC, machine.reg_read(UC_ARM64_REG_LR))
        elif address == 598160:
            machine.reg_write(UC_ARM64_REG_X0, mode)
            machine.reg_write(UC_ARM64_REG_PC, machine.reg_read(UC_ARM64_REG_LR))
        elif address in (776108, 776112):
            hits.append((0 if address == 776108 else machine.reg_read(UC_ARM64_REG_X10), machine.reg_read(UC_ARM64_REG_X9)))
            machine.emu_stop()
    cpu.hook_add(UC_HOOK_CODE, hook)
    cpu.reg_write(UC_ARM64_REG_X0, len(rows))
    cpu.reg_write(UC_ARM64_REG_X1, 268435456)
    cpu.reg_write(UC_ARM64_REG_X2, mode)
    cpu.reg_write(UC_ARM64_REG_SP, 805433344)
    cpu.reg_write(UC_ARM64_REG_LR, 805306368)
    cpu.emu_start(772736, 805306368, count=1000000)
    assert registered == [row['key'] for row in rows], 'Flag lookup order changed'
    by_group = {}
    for group, count in groups.items():
        base = CACHE + mode * TITLE_STRIDE + (group - 1) * GROUP_STRIDE
        actual_count, = struct.unpack('<H', cpu.mem_read(base, 2))
        assert count == actual_count
        expected = [row for row in rows if row['group'] == group]
        for index, row in enumerate(expected):
            pointer = base + index * ENTRY_STRIDE
            handle, ident = struct.unpack('<HH', cpu.mem_read(pointer + 2, 4))
            assert handle == keys[row['key']] and ident == row['id']
            for field, off in (('term', 6), ('reading', 86), ('definition', 166)):
                assert cstring(cpu, pointer + off).decode('utf-8') == row[field]
            by_group[row['id']] = (group - 1, index)
    cpu.mem_write(3151560, struct.pack('<Q', CACHE))
    for row in rows:
        hits.clear()
        cpu.reg_write(UC_ARM64_REG_X0, row['id'])
        cpu.reg_write(UC_ARM64_REG_SP, 805433344)
        cpu.reg_write(UC_ARM64_REG_LR, 805306368)
        cpu.emu_start(775024, 805306368, count=1000000)
        assert hits and hits[-1] == by_group[row['id']], (row, hits, by_group[row['id']])
    return {'native_loader': '0xBCA80', 'native_id_finder': '0xBD370', 'entries': len(rows), 'groups': dict(groups), 'maximum_group': max(groups.values()), 'source_stride': 914, 'cache_stride': 864, 'definition_capacity_including_nul': 698, 'flag_lookup_order': registered, 'all_ids_found': len(rows), 'external_stubs': ['libc strcpy', 'flag-key lookup', 'active title selector'], 'runtime_tested': False}
