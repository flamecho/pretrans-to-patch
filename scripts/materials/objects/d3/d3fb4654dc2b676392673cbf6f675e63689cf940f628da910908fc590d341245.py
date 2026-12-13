raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import struct, subprocess
ROOT = Path(__file__).parent
BASE = 3935900
b = bytearray((ROOT / 'input/projector_3935900.dir').read_bytes())
k = b.index(b'pamm')
head, width, count = struct.unpack_from('<HHI', b, k + 8)
struct.pack_into('<I', b, 24, struct.unpack_from('<I', b, 24)[0] - BASE)
for i in range(count):
    p = k + 8 + head + i * width + 8
    off = struct.unpack_from('<I', b, p)[0]
    if BASE <= off < BASE + len(b):
        struct.pack_into('<I', b, p, off - BASE)
target = ROOT / 'input/projector.dir'
target.write_bytes(b)
r = subprocess.run([str(ROOT / 'bin/projectorrays-0.2.0.exe'), 'decompile', str(target), '-o', str(ROOT / 'decompiled'), '--dump-json', '--dump-scripts'], capture_output=True)
(ROOT / 'projector.decompile.log').write_bytes(r.stdout + r.stderr)
print('Projector', r.returncode, (r.stdout + r.stderr).decode('utf-8', 'replace')[:1000])
if r.returncode:
    raise SystemExit(r.returncode)
for p in (ROOT / 'decompiled/projector').rglob('*.ls'):
    out = ROOT / 'lingo/projector' / p.name
    out.parent.mkdir(exist_ok=True)
    out.write_text(p.read_bytes().decode('cp932'), encoding='utf-8', newline='\n')
print('Scripts', len(list((ROOT / 'lingo/projector').glob('*.ls'))))
