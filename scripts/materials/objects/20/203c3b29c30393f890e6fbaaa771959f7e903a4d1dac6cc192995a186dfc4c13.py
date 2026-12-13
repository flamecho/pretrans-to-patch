raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, struct, re, collections
sys.path.insert(0, 'tools')
from ozmafia_extract import mrgd00_members, mzx0_decompress
blob = open('_w_W3_steam/romfs/allscr.mrg', 'rb').read()
cnt, mem = mrgd00_members(blob)
nam = mem[0]
names = [nam[i:i + 32][:30].rstrip(b'\x00').decode('cp932', 'replace') for i in range(0, len(nam) - 31, 32)]
names = [n for n in names if n.strip()]
ops = collections.Counter()
withref = collections.Counter()
for i, nm in enumerate(names):
    b = mem[3 + i]
    if b[:4] == b'MZX0':
        ex = struct.unpack('<L', b[4:8])[0]
        raw = mzx0_decompress(b[8:], len(b) - 8, ex)
    else:
        raw = b
    t = raw.decode('cp932', 'replace')
    for m in re.finditer('_([A-Za-z][A-Za-z0-9]*)\\(', t):
        ops[m.group(1)] += 1
    for st in t.split(';'):
        if '$' in st:
            m = re.match('_([A-Za-z][A-Za-z0-9]*)\\(', st)
            withref[m.group(1) if m else '(none)'] += 1
print('ops', ops.most_common(12))
print('stmt-with-$ by op', withref.most_common(12))
sample = 0
for i, nm in enumerate(names):
    b = mem[3 + i]
    if b[:4] == b'MZX0':
        ex = struct.unpack('<L', b[4:8])[0]
        raw = mzx0_decompress(b[8:], len(b) - 8, ex)
    else:
        raw = b
    t = raw.decode('cp932', 'replace')
    for st in t.split(';'):
        if '$' in st and sample < 12:
            print(repr(st))
            sample += 1
    if sample >= 12:
        break
