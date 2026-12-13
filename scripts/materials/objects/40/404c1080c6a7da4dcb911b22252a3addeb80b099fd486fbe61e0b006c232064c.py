"""Steam Prison (NS) allscr.mrg / script_text.mrg 探查"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys, io, re
sys.path.insert(0, 'tools')
from ozmafia_extract import mrgd00_members, mzx0_decompress

def probe(path, show=6):
    blob = open(path, 'rb').read()
    cnt, members = mrgd00_members(blob)
    print('==', path, 'count', cnt, 'file', len(blob))
    for i, m in enumerate(members[:show]):
        head = m[:8]
        kind = 'MZX0' if head[:4] == b'MZX0' else 'MRG/' + m[:4].decode('latin1')
        raw = m
        if head[:4] == b'MZX0':
            ex = struct.unpack('<L', m[4:8])[0]
            raw = mzx0_decompress(m[8:], len(m) - 8, ex)
        jp = sum((1 for k in range(0, len(raw) - 1, 2) if 12352 <= raw[k] | raw[k + 1] << 8 <= 40959))
        print('  [%d] %s size %d -> %d, utf16-jp-ish %d' % (i, kind, len(m), len(raw), jp))
        print('      head:', raw[:80])
    return (cnt, members)
if __name__ == '__main__':
    probe('_w_W3_steam/romfs/allscr.mrg')
    probe('_w_W3_steam/romfs/script_text.mrg')
