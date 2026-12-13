"""CPU-only original PNG decoder harness; no game or SDK/hardware entrypoint.

Maps the verified flat main, applies ELF data relocations, and provides bounded
heap/libc shims. Calls only the pure PNG-to-RGBA function at 0x75620.
"""
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import argparse
import io
import json
import struct
import time
import hashlib
from PIL import Image
from unicorn import Uc, UcError, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3, UC_ARM64_REG_PC, UC_ARM64_REG_LR, UC_ARM64_REG_SP, UC_ARM64_REG_CPACR_EL1
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_1df7be69b7')
REGS = (UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3)

def dynamic(data):
    mod = struct.unpack_from('<I', data, 4)[0]
    assert data[mod:mod + 4] == b'MOD0'
    at = mod + struct.unpack_from('<I', data, mod + 4)[0]
    tags = {}
    while True:
        tag, value = struct.unpack_from('<QQ', data, at)
        at += 16
        if not tag:
            break
        tags[tag] = value
    relocations = []
    for pointer, size in ((tags.get(7, 0), tags.get(8, 0)), (tags.get(23, 0), tags.get(2, 0))):
        if size:
            relocations.extend(struct.iter_unpack('<QQq', data[pointer:pointer + size]))
    return (tags, relocations)

def run(blob, limit=600000000):
    native = (WORK / 'main.flat').read_bytes()
    tags, relocs = dynamic(native)
    u = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    u.mem_map(0, 134217728)
    u.mem_write(0, native)
    u.reg_write(UC_ARM64_REG_CPACR_EL1, 3 << 20)
    heap = 268435456
    u.mem_map(heap, 268435456)
    u.mem_map(805306368, len(blob) + 65535 & ~65535)
    u.mem_write(805306368, blob)
    u.mem_map(1073741824, 1048576)
    u.mem_map(1342177280, 2097152)
    callbacks = {}
    imports = {}
    allocations = {}
    stats = {'libc_calls': 0, 'allocations': 0, 'allocated_bytes': 0}
    head = heap

    def cstring(addr, cap=1000000):
        parts = []
        n = 0
        while n < cap:
            b = bytes(u.mem_read(addr + n, min(256, cap - n)))
            end = b.find(b'\x00')
            if end >= 0:
                return b''.join(parts) + b[:end]
            parts.append(b)
            n += len(b)
        raise ValueError('Native string exceeds bounded shim capacity')

    def allocate(n):
        nonlocal head
        n = max(n, 1)
        p = head
        head += n + 31 & ~31
        assert head < heap + 268435456, ('isolated decoder heap cap', n, head - heap)
        allocations[p] = n
        stats['allocations'] += 1
        stats['allocated_bytes'] += n
        return p

    def symbol(index):
        entry = tags[6] + index * 24
        name = struct.unpack_from('<I', native, entry)[0]
        at = tags[5] + name
        return native[at:native.index(0, at)].decode()
    for dest, info, addend in relocs:
        kind = info & 4294967295
        index = info >> 32
        if kind == 1027:
            u.mem_write(dest, struct.pack('<Q', addend))
            continue
        if kind not in (257, 1025, 1026):
            raise ValueError(('unsupported relocation', hex(kind)))
        name = symbol(index)
        if name not in imports:
            addr = 1073741824 + len(imports) * 16
            imports[name] = addr
            callbacks[addr] = name
            u.mem_write(addr, b'\xc0\x03_\xd6')
        u.mem_write(dest, struct.pack('<Q', imports[name] + (addend if kind == 257 else 0)))

    def dispatch(name):
        a, b, c, d = (u.reg_read(r) for r in REGS)
        stats['libc_calls'] += 1
        value = 0
        if name in ('malloc', '_malloc', 'operator_new', 'game_alloc'):
            value = allocate(a)
        elif name in ('calloc', '_calloc'):
            value = allocate(a * b)
        elif name in ('free', '_free', 'game_free'):
            value = 0
        elif name in ('realloc', '_realloc'):
            value = allocate(b)
            if a:
                u.mem_write(value, bytes(u.mem_read(a, min(allocations.get(a, 0), b))))
        elif name in ('memcpy', 'memmove', '_memcpy', '__memcpy_chk'):
            assert c <= 268435456
            u.mem_write(a, bytes(u.mem_read(b, c)))
            value = a
        elif name in ('memset', '_memset', '__memset_chk'):
            assert c <= 268435456
            u.mem_write(a, bytes([b & 255]) * c)
            value = a
        elif name in ('memcmp', '_memcmp'):
            x, y = (bytes(u.mem_read(a, c)), bytes(u.mem_read(b, c)))
            value = (x > y) - (x < y)
        elif name in ('strlen', '_strlen'):
            value = len(cstring(a))
        elif name in ('strcmp', '_strcmp'):
            x, y = (cstring(a), cstring(b))
            value = (x > y) - (x < y)
        elif name in ('strncmp', '_strncmp'):
            x, y = (cstring(a)[:c], cstring(b)[:c])
            value = (x > y) - (x < y)
        elif name in ('strcpy', '_strcpy'):
            x = cstring(b) + b'\x00'
            u.mem_write(a, x)
            value = a
        elif name in ('strncpy', '_strncpy'):
            x = cstring(b)[:c]
            u.mem_write(a, x + b'\x00' * (c - len(x)))
            value = a
        elif 'setjmp' in name:
            value = 0
        elif name in ('fprintf', 'printf', 'fputs', 'puts', 'fflush'):
            value = 0
        elif name in ('__errno', '__errno_location'):
            value = 1343291392
        elif name == 'isolated_texture_limit':
            assert a == 3379
            u.mem_write(b, struct.pack('<I', 16384))
            value = 0
        elif name == '_ZN2nn4util11ReferSymbolEPKv':
            value = 0
        elif name in ('abort', 'exit', 'longjmp', '_longjmp', '__stack_chk_fail'):
            raise RuntimeError(('native decoder error path', name, hex(u.reg_read(UC_ARM64_REG_LR))))
        else:
            raise RuntimeError(('unhandled pure-function dependency', name, hex(u.reg_read(UC_ARM64_REG_LR))))
        u.reg_write(UC_ARM64_REG_X0, value & 18446744073709551615)
        u.reg_write(UC_ARM64_REG_PC, u.reg_read(UC_ARM64_REG_LR))

    def imported(machine, address, size, user):
        dispatch(callbacks[address])
    u.hook_add(UC_HOOK_CODE, imported, begin=1073741824, end=1074790399)
    for addr, name in ((18240, 'game_alloc'), (388480, 'game_alloc'), (389104, 'game_free'), (421520, 'isolated_texture_limit')):

        def shim(machine, address, size, user, label=name):
            dispatch(label)
        u.hook_add(UC_HOOK_CODE, shim, begin=addr, end=addr)
    stop = 1342177280
    u.reg_write(UC_ARM64_REG_LR, stop)
    u.reg_write(UC_ARM64_REG_SP, 1343221760)
    u.reg_write(UC_ARM64_REG_X0, 805306368)
    u.reg_write(UC_ARM64_REG_X1, 1343225856)
    started = time.monotonic()
    try:
        u.emu_start(480800, stop, count=limit)
    except UcError:
        pc = u.reg_read(UC_ARM64_REG_PC)
        print('ISOLATED_FAULT', hex(pc), 'LR', hex(u.reg_read(UC_ARM64_REG_LR)), 'X0', hex(u.reg_read(UC_ARM64_REG_X0)), 'X1', hex(u.reg_read(UC_ARM64_REG_X1)), stats, flush=True)
        from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
        c = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
        for ins in c.disasm(bytes(u.mem_read(max(0, pc - 16), 64)), max(0, pc - 16)):
            print(hex(ins.address), ins.mnemonic, ins.op_str, flush=True)
        raise
    pc = u.reg_read(UC_ARM64_REG_PC)
    elapsed = round(time.monotonic() - started, 3)
    if pc != stop:
        return dict(stats, complete=False, instruction_budget=limit, final_pc=hex(pc), elapsed_seconds=elapsed, runtime_tested=False)
    result = u.reg_read(UC_ARM64_REG_X0)
    assert result
    width, height, depth = struct.unpack('<3I', u.mem_read(1343225856, 12))
    assert width and height and (depth in (3, 4, 24, 32, 8, 6408)), ('native PNG info', width, height, depth, stats)
    expected = Image.open(io.BytesIO(blob)).convert('RGBA')
    assert (width, height) == expected.size
    actual = bytes(u.mem_read(result, width * height * 4))
    assert actual == expected.tobytes(), ('native pixel orientation/channel mismatch', width, height, depth)
    return dict(stats, complete=True, width=width, height=height, depth=depth, pixel_sha256=hashlib.sha256(actual).hexdigest(), elapsed_seconds=elapsed, isolated_texture_limit_stub=16384, runtime_tested=False)

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--font', choices=('original', 'patched'))
    p.add_argument('--limit', type=int, default=600000000)
    a = p.parse_args()
    if a.font:
        path = WORK / ('FONTMARU.bin' if a.font == 'original' else 'fonts_ready/FONTMARU')
        blob = path.read_bytes()
    else:
        image = Image.new('RGBA', (32, 32), (255, 255, 255, 0))
        image.paste((80, 160, 240, 255), (3, 5, 20, 24))
        out = io.BytesIO()
        image.save(out, format='PNG')
        blob = out.getvalue()
    print(json.dumps(run(blob, limit=a.limit), ensure_ascii=False), flush=True)
if __name__ == '__main__':
    main()
