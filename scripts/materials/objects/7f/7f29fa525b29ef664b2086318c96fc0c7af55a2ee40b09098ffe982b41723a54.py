raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import sys, struct, json, hashlib, datetime
sys.path.insert(0, _ptp_config.value('input_55ff8cf664'))
from unicorn import *
from unicorn.mips_const import *
P = Path(_ptp_config.value('input_725ca32e35'))
elf = P.read_bytes()
phoff = struct.unpack_from('<I', elf, 28)[0]
phsize, phnum = struct.unpack_from('<HH', elf, 42)
ph = [struct.unpack_from('<8I', elf, phoff + i * phsize) for i in range(phnum)]
u = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
u.mem_map(0, 67108864)
for h in ph:
    if h[0] == 1 and h[4]:
        u.mem_write(h[2], elf[h[1]:h[1] + h[4]])

def word(a, v):
    u.mem_write(a, struct.pack('<I', v))
obj = 50331648
word(739972, obj)
for off, val in ((5048, 513476), (5052, 130), (5056, 513744), (5060, 513874), (5064, 513607), (5032, 18), (5068, 795588), (5072, 795440)):
    word(obj + off, val)
regs = (UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_A3, UC_MIPS_REG_T0, UC_MIPS_REG_T1, UC_MIPS_REG_T2, UC_MIPS_REG_T3)

def call(a, args):
    for r, v in zip(regs, args):
        u.reg_write(r, v)
    u.reg_write(UC_MIPS_REG_SP, 66977792)
    u.reg_write(UC_MIPS_REG_RA, 67043328)
    u.emu_start(a, 67043328, count=500000)
    assert u.reg_read(UC_MIPS_REG_PC) == 67043328, hex(u.reg_read(UC_MIPS_REG_PC))
    return u.reg_read(UC_MIPS_REG_V0)

def measure(s, columns=255):
    u.mem_write(50397184, s.encode('cp932') + b'\x00')
    u.mem_write(50462720, bytes(8))
    call(363324, (0, 50397184, 4, columns, 14, 50462720, 50462722))
    return struct.unpack('<HH', bytes(u.mem_read(50462720, 4)))
cases = {s: {str(c): measure(s, c) for c in (255, 28)} for s in ('春' * 28, '春' * 29, '春' * 28 + '\n' + '春' * 28 + '\n' + '春' * 28, 'ABCxyz0123', '，。…―「」')}
assert cases['春' * 28]['255'] == (392, 14)
assert cases['春' * 29]['28'] == (392, 32)
assert cases['春' * 28 + '\n' + '春' * 28 + '\n' + '春' * 28]['28'] == (392, 50)
name_cases = []
for s, n in [('「『リリー』、こちらへ」', '春花月'), ('『リリー』と『リリー』', 'ABCDEFGHI')]:
    u.mem_write(50397184, s.encode('cp932') + b'\x00')
    u.mem_write(50462720, bytes(1024))
    u.mem_write(50528256, n.encode('cp932') + b'\x00')
    call(8652, (0, 50462720, 50397184, 50528256))
    r = bytes(u.mem_read(50462720, 1024)).split(b'\x00')[0].decode('cp932')
    assert r == s.replace('『リリー』', n)
    name_cases.append({'source': s, 'name': n, 'result': r})
result = {'source_elf_sha256': hashlib.sha256(elf).hexdigest(), 'scope': 'Isolated original MIPS scalar invocations, no game/PSP emulator boot or GPU', 'metrics_function': '0x58B3C', 'advance_function': '0x339A0', 'metrics_cases': cases, 'name_helper': '0x21CC', 'name_template': '0xB5858 = 『リリー』', 'name_cases': name_cases, 'runtime_tested': False}
root = Path(_ptp_config.value('input_dc5da44aa4'))
(root / 'original-scalar-checks.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(result, ensure_ascii=False, indent=2))
