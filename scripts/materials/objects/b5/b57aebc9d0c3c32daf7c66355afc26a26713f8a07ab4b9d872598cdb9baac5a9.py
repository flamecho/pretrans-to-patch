"""Repair stale native range counts, then emulate the real endian consumer."""
import _ptp_source_config_ddac50ad89 as _ptp_config
from pathlib import Path
import argparse
import json
import struct
import hashlib
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_LR, UC_ARM64_REG_SP
from bws_ffu_font import read_uf, write_uf, byte_order

def repair(blob):
    endian = byte_order(blob)
    start, table = struct.unpack_from(endian + 'II', blob, 20)
    count = (table - start) // 12
    assert (table - start) % 12 == 0 and 0 < count <= 65535
    old = struct.unpack_from(endian + 'H', blob, 2)[0]
    patched = bytearray(blob)
    struct.pack_into(endian + 'H', patched, 2, count)
    assert patched[:2] == blob[:2] and patched[4:] == blob[4:]
    f = read_uf(patched)
    assert write_uf(f) == patched
    return (bytes(patched), old, count)

def verify_native(work, blob, name):
    f = read_uf(blob)
    native = (work / 'main.flat').read_bytes()
    machine = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    machine.mem_map(0, len(native) + 65535 & ~65535)
    machine.mem_write(0, native)
    base = 268435456
    machine.mem_map(base, len(blob) + 65535 & ~65535)
    machine.mem_write(base, blob)
    machine.mem_map(536870912, 65536)
    machine.reg_write(UC_ARM64_REG_X0, 0)
    machine.reg_write(UC_ARM64_REG_X1, base)
    machine.reg_write(UC_ARM64_REG_LR, 536870912)
    machine.reg_write(UC_ARM64_REG_SP, 536932352)
    machine.emu_start(1420608 if name == 'bws' else 1430512, 536870912, count=2000000)
    assert machine.reg_read(UC_ARM64_REG_X0) in (0, 1)
    raw = bytes(machine.mem_read(base, len(blob)))
    count = struct.unpack_from('<H', raw, 2)[0]
    start, table, pixels = struct.unpack_from('<3I', raw, 20)
    assert count == (table - start) // 12
    ranges = [struct.unpack_from('<3I', raw, start + 12 * i) for i in range(count)]
    lookup = {code: first + code - lo for lo, hi, first in ranges for code in range(lo, hi)}
    assert lookup == f.mapping
    for code, idx in lookup.items():
        w, h, n, offset = struct.unpack_from('<BBHI', raw, table + 8 * idx)
        assert (w, h, raw[pixels + offset:pixels + offset + n]) == f.glyphs[idx]
    return {'native_normalizer': hex(1420608 if name == 'bws' else 1430512), 'native_ranges': count, 'native_lookup_codes': len(lookup), 'glyph_entries': len(f.glyphs)}

def main():
    p = argparse.ArgumentParser()
    p.add_argument('game', choices=('bws', 'ghp'))
    a = p.parse_args()
    root = Path(__file__).resolve().parents[1]
    work = root / (_ptp_config.value('input_06b22a885d') + a.game)
    source = work / 'fonts' / ('msgfont_zh.ffu' if a.game == 'bws' else 'advfont_zh.ffu')
    blob = source.read_bytes()
    new, before, after = repair(blob)
    out = work / 'font_repair'
    out.mkdir(exist_ok=True)
    (out / source.name).write_bytes(new)
    result = {'game': a.game, 'old_header_ranges': before, 'actual_ranges': after, 'changed_bytes': [i for i, (x, y) in enumerate(zip(blob, new)) if x != y], 'old_truncated_ranges': after - before, 'sha256': hashlib.sha256(new).hexdigest(), 'consumer': verify_native(work, new, a.game), 'runtime_tested': False}
    (out / 'header_proof.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False), flush=True)
if __name__ == '__main__':
    main()
