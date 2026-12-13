raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, struct, re
from pathlib import Path
W = Path(__file__).resolve().parent
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, str(W / 'pydeps'))
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_ARM
elf_path = W / 'main.elf'
if '--elf' in sys.argv:
    at = sys.argv.index('--elf')
    elf_path = Path(sys.argv[at + 1])
    del sys.argv[at:at + 2]
B = elf_path.read_bytes()
PH = [struct.unpack_from('<8I', B, struct.unpack_from('<I', B, 28)[0] + i * 32) for i in range(struct.unpack_from('<H', B, 44)[0])]

def offset(v):
    for kind, off, va, pa, size, *_ in PH:
        if kind == 1 and va <= v < va + size:
            return off + v - va
    raise ValueError(hex(v))

def va(off):
    for kind, at, v, pa, size, *_ in PH:
        if kind == 1 and at <= off < at + size:
            return v + off - at
    return off
mode = sys.argv[1]
if mode == 'asm':
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB if '--arm' not in sys.argv else CS_MODE_ARM)
    md.skipdata = True
    for a, b in zip(sys.argv[2::2], sys.argv[3::2]):
        if a == '--arm' or b == '--arm':
            continue
        a, b = (int(a, 0), int(b, 0))
        for i in md.disasm(B[a:b], va(a)):
            print(f'{i.address:08x} [{offset(i.address):x}] {i.mnemonic} {i.op_str}')
elif mode == 'words':
    for a, b in zip(sys.argv[2::2], sys.argv[3::2]):
        a, b = (int(a, 0), int(b, 0))
        for p in range(a, b, 4):
            v = struct.unpack_from('<I', B, p)[0]
            try:
                s = repr(B[offset(v):offset(v) + 55].split(b'\x00')[0])
            except ValueError:
                s = ''
            print(f'{p:08x} va {va(p):08x}: {v:08x} {s}')
elif mode == 'xref':
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    md.skipdata = True
    targets = set((int(x, 0) for x in sys.argv[2:]))
    for i in md.disasm(B[224:847872], 2164260864):
        if i.mnemonic.startswith('bl') and i.op_str.startswith('#') and (int(i.op_str[1:], 0) in targets):
            print(f'{i.address:08x} [{offset(i.address):x}] {i.mnemonic} {i.op_str}')
elif mode == 'ptr':
    for x in sys.argv[2:]:
        v = int(x, 0)
        needle = struct.pack('<I', v)
        print(hex(v), [(hex(m.start()), hex(va(m.start()))) for m in re.finditer(re.escape(needle), B)])
