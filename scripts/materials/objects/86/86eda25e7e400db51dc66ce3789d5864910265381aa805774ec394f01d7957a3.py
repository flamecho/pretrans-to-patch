raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, collections
sys.path.insert(0, _ptp_config.value('input_8c53f82a73'))
from cdar import CDAR
cd = CDAR(_ptp_config.value('input_386ee5182e'))
known = {1: 103, 2: 130, 3: 102, 4: 380, 5: 371, 6: 345, 8: 68, 9: 26, 10: 345, 12: 160, 13: 372, 14: 0, 15: 1, 16: 2, 17: 3, 18: 4, 19: 5, 20: 50, 21: 6, 22: 379, 23: 7, 24: 51, 25: 8, 26: 28, 27: 9, 28: 160, 29: 10, 30: 58, 31: 11, 32: 0, 33: 56, 34: 12, 35: 52, 36: 13, 37: 54, 38: 64, 39: 375, 40: 15, 41: 60, 42: 16, 44: 133, 45: 17, 46: 62, 47: 39, 48: 63, 49: 19, 50: 64, 51: 20, 52: 40, 53: 55, 54: 23, 55: 24, 56: 25, 57: 65, 58: 132, 59: 67, 60: 53, 62: 376, 63: 32, 65: 66, 66: 68, 68: 27, 70: 74, 71: 39, 72: 31, 73: 348, 74: 23, 75: 34, 76: 130, 77: 6, 80: 132, 81: 39, 82: 40, 83: 41, 84: 42, 85: 43, 86: 44, 87: 45, 88: 48, 89: 129, 90: 59, 103: 100, 122: 70, 126: 22, 127: -1}
patA = b'\x00\x00\x01\x00\x02\x00\x03\x00\x04\x00\x05\x00'
patA2 = b'\x00\x00\x01\x00\x02\x00\x03\x00\x04\x00\x05\x002\x00'
patB = bytes([85, 0, 86, 0, 87, 0, 88, 0, 89, 0, 90, 0])
codes_all = [c for c in known if known[c] >= 0]

def match_at(buf, off):
    ok = tot = 0
    for c in codes_all:
        g = known[c]
        if off + c * 2 + 1 >= len(buf):
            continue
        v = buf[off + c * 2] | buf[off + c * 2 + 1] << 8
        tot += 1
        if v == g:
            ok += 1
    return (ok, tot)

def scan_blob(name, blob, out):
    if len(blob) < 512:
        return
    for pat in (patA, patA2, patB):
        start = 0
        while True:
            i = blob.find(pat, start)
            if i < 0:
                break
            off = i - 28
            ok, tot = match_at(blob, off)
            if tot > 0 and ok >= 40:
                out.append((name, i, off, ok, tot, len(blob)))
            start = i + 1
hits = []
for i in range(cd.count):
    off, decomp, comp = cd.entries[i]
    try:
        d = cd.data(i)
    except Exception:
        continue
    scan_blob('top%d' % i, d, hits)
print('top-level hits:', len(hits))
for h in hits[:30]:
    print(' ', h)

class MemCDAR:

    def __init__(self, b):
        magic, unk1, cnt, unk2 = struct.unpack_from('<4sIII', b, 0)
        if magic != b'CDAR':
            raise ValueError()
        self.count = cnt
        ent_off = 16 + 4 * cnt + 15 & ~15
        raw = b[ent_off:ent_off + 12 * cnt]
        self.entries = [struct.unpack_from('<III', raw, 12 * j) for j in range(cnt)]

    def data(self, j):
        o, ds, s = self.entries[j]
        blob = self.b[o:o + s]
        if len(blob) >= 2 and blob[0] == 120:
            try:
                return zlib.decompress(blob)
            except Exception:
                return blob
        return blob
nested = []
for i in range(cd.count):
    try:
        d = cd.data(i)
    except Exception:
        continue
    if d[:4] == b'CDAR':
        nested.append((i, d))
print('nested CDARs:', len(nested))
for pid, blob in nested:
    try:
        sub = MemCDAR(blob)
    except Exception:
        continue
    for j in range(sub.count):
        try:
            d = sub.data(j)
        except Exception:
            continue
        scan_blob('n%d.%d' % (pid, j), d, hits)
print('total hits (top+nested):', len(hits))
for h in hits:
    print(' ', h)
