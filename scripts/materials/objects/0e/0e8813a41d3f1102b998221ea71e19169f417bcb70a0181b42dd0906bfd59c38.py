raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, struct, re, collections
sys.path.insert(0, 'tools')
from ozmafia_extract import mrgd00_members, mzx0_decompress
blob = open('_w_W3_steam/romfs/allscr.mrg', 'rb').read()
cnt, mem = mrgd00_members(blob)
nam = mem[0]
names = [nam[i:i + 32][:30].rstrip(b'\x00').decode('cp932', 'replace') for i in range(0, len(nam) - 31, 32)]
names = [n for n in names if n.strip()]
seen = collections.defaultdict(list)
for i, nm in enumerate(names):
    b = mem[3 + i]
    if b[:4] == b'MZX0':
        ex = struct.unpack('<L', b[4:8])[0]
        raw = mzx0_decompress(b[8:], len(b) - 8, ex)
    else:
        raw = b
    t = raw.decode('cp932', 'replace')
    for st in t.split(';'):
        if '$' not in st:
            continue
        m = re.match('_([A-Za-z][A-Za-z0-9]*)\\(', st)
        k = m.group(1)[:4] if m else '(none)'
        if len(seen[k]) < 3:
            seen[k].append((nm, st))
for k in ('MSAD', 'SELR', 'SELZ', 'SELX', 'LVSV', 'LVSO'):
    print('==', k, len(seen[k]))
    for nm, st in seen[k]:
        print('   ', nm, '|', st)
