raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, struct, re
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
W = Path(__file__).resolve().parent
sys.path.insert(0, str(W / 'pydeps'))
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
blob = (W / 'main.flat').read_bytes()
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
md.skipdata = True
mode = sys.argv[1]
if mode == 'asm':
    for a, b in zip(sys.argv[2::2], sys.argv[3::2]):
        a, b = (int(a, 0), int(b, 0))
        for x in md.disasm(blob[a:b], a):
            print(f'{x.address:08x} {x.mnemonic} {x.op_str}')
elif mode == 'match':
    pat = re.compile(sys.argv[2])
    for x in md.disasm(blob[:2510848], 0):
        if pat.search(f'{x.mnemonic} {x.op_str}'):
            print(f'{x.address:08x} {x.mnemonic} {x.op_str}')
elif mode == 'str':
    for a in sys.argv[2:]:
        off = int(a, 0)
        print(hex(off), repr(blob[off:off + 120].split(b'\x00')[0]))
