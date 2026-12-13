"""Bounded native height extension, natural scale/baseline/advance unchanged."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import sys
import json
import struct
import re
import random
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'pydeps'), str(WORK.parent / 'tools')]
from a64_refs import refs
from keystone import Ks, KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm64_const import *
from build_yamiiro_native_ui import apply_ips, make_ips
assembler = Ks(KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN)

def asm(code, address):
    return bytes(assembler.asm(code, address)[0])

def float_bits(value):
    return struct.unpack('<I', struct.pack('<f', value))[0]
if __name__ == '__main__':
    original = (WORK / 'main.flat').read_bytes()
    native_path, = (WORK / 'native_ready').glob('*.ips')
    current = bytearray(apply_ips(original, native_path.read_bytes()))
    text_size = struct.unpack_from('<I', (WORK / 'main').read_bytes(), 24)[0]
    direct_targets = set(refs(original, text_size).values())
    for position in range(0, text_size, 4):
        word = struct.unpack_from('<I', original, position)[0]
        if word & 2080374784 == 335544320:
            delta = word & 67108863
            if delta & 33554432:
                delta -= 67108864
            direct_targets.add(position + delta * 4)
        elif word & 4278190096 == 1409286144 or word & 2113929216 == 872415232:
            delta = word >> 5 & 524287
            if delta & 262144:
                delta -= 524288
            direct_targets.add(position + delta * 4)
        elif word & 2113929216 == 905969664:
            delta = word >> 5 & 16383
            if delta & 8192:
                delta -= 16384
            direct_targets.add(position + delta * 4)
    pads = []
    for match in re.finditer(b'\\x00{12,}', original[:text_size]):
        pos = match.start()
        if not 262144 <= pos < 655360 or pos % 4 or original[pos - 4:pos] != asm('ret', pos - 4):
            continue
        if current[pos:pos + 12] != bytes(12) or any((pos <= target < pos + 12 for target in direct_targets)):
            continue
        if any((original.find(struct.pack('<Q', target), text_size) >= 0 for target in range(pos, pos + 12, 4))):
            continue
        pads.append(pos)
    assert len(pads) >= 6, pads
    records = []
    for index, (site, callee) in enumerate(((551856, 550748), (553404, 553420))):
        assert original[site:site + 4] == asm(f'bl {callee}', site)
        a, b, c = pads[index * 3:index * 3 + 3]
        for address, code in ((a, f'ldr w9, [x0, #12]; sub w9, w9, #1; b {b}'), (b, f'scvtf s18, w9; fdiv s18, s18, s7; b {c}'), (c, f'fmul s3, s3, s18; fmul s7, s7, s18; b {callee}')):
            payload = asm(code, address)
            assert len(payload) == 12 and original[address:address + 12] == bytes(12)
            current[address:address + 12] = payload
        current[site:site + 4] = asm(f'bl {a}', site)
        records.append({'site': site, 'callee': callee, 'padding': [a, b, c], 'formula': 'quad_height *= (cell-1)/nominal; sample_height = cell-1; other geometry unchanged'})
    checks = []
    for record in records:
        for nominal in (16, 24, 37, 48, 52, 56):
            cell = max(nominal + 1, __import__('math').ceil(nominal * 1.7) + 2)
            for display in (nominal, nominal * 0.65, nominal * 1.25):
                machine = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
                machine.mem_map(0, 4194304)
                machine.mem_write(0, bytes(current))
                obj = 4128768
                machine.mem_write(obj + 12, struct.pack('<I', cell))
                machine.reg_write(UC_ARM64_REG_X0, obj)
                machine.reg_write(UC_ARM64_REG_S7, float_bits(float(nominal)))
                machine.reg_write(UC_ARM64_REG_S3, float_bits(float(display)))
                for r, value in ((UC_ARM64_REG_S0, 33.5), (UC_ARM64_REG_S1, 97.25), (UC_ARM64_REG_S2, 48.0), (UC_ARM64_REG_S6, 27.0)):
                    machine.reg_write(r, float_bits(value))
                machine.emu_start(record['site'], record['callee'], count=24)
                f = lambda r: struct.unpack('<f', struct.pack('<I', machine.reg_read(r)))[0]
                assert machine.reg_read(UC_ARM64_REG_PC) == record['callee']
                assert machine.reg_read(UC_ARM64_REG_LR) == record['site'] + 4
                assert abs(f(UC_ARM64_REG_S7) - (cell - 1)) < 0.0001
                assert abs(f(UC_ARM64_REG_S3) - display * (cell - 1) / nominal) < 0.0001
                assert f(UC_ARM64_REG_S0) == 33.5 and f(UC_ARM64_REG_S1) == 97.25
                assert f(UC_ARM64_REG_S2) == 48 and f(UC_ARM64_REG_S6) == 27
                checks.append({'site': record['site'], 'nominal': nominal, 'display': display, 'passed': True})
    deltas = {}
    i = 0
    while i < len(original):
        if current[i] == original[i]:
            i += 1
            continue
        start = i
        while i < len(original) and current[i] != original[i] and (i - start < 60000):
            i += 1
        deltas[start] = bytes(current[start:i])
    ips = make_ips(deltas)
    assert apply_ips(original, ips) == current
    native_path.write_bytes(ips)
    (WORK / 'native_ready/main.patched.flat').write_bytes(current)
    (WORK / 'native_ready/sampler_proof.json').write_text(json.dumps({'hooks': records, 'cpu_tests': checks, 'runtime_tested': False, 'native_pixel_scale_preserved': True, 'no_font_shrinking': True}, indent=2), encoding='utf-8')
    print('SAMPLER CPU CHECKS PASSED', len(checks), records, flush=True)
