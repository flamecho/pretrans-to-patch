raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, collections
sys.path.insert(0, _ptp_config.value('input_a624563171'))
from cdar import CDAR
cd = CDAR(_ptp_config.value('input_224fa1ac60'))
known = {1: 103, 2: 130, 3: 102, 4: 380, 5: 371, 6: 345, 8: 68, 9: 26, 10: 345, 12: 160, 13: 372, 14: 0, 15: 1, 16: 2, 17: 3, 18: 4, 19: 5, 20: 50, 21: 6, 22: 379, 23: 7, 24: 51, 25: 8, 26: 28, 27: 9, 28: 160, 29: 10, 30: 58, 31: 11, 32: 0, 33: 56, 34: 12, 35: 52, 36: 13, 37: 54, 38: 64, 39: 375, 40: 15, 41: 60, 42: 16, 44: 133, 45: 17, 46: 62, 47: 39, 48: 63, 49: 19, 50: 64, 51: 20, 52: 40, 53: 55, 54: 23, 55: 24, 56: 25, 57: 65, 58: 132, 59: 67, 60: 53, 62: 376, 63: 32, 65: 66, 66: 68, 68: 27, 70: 74, 71: 39, 72: 31, 73: 348, 74: 23, 75: 34, 76: 130, 77: 6, 80: 132, 81: 39, 82: 40, 83: 41, 84: 42, 85: 43, 86: 44, 87: 45, 88: 48, 89: 129, 90: 59, 103: 100, 122: 70, 126: 22, 127: -1}
known179 = {1: 253, 2: 165, 3: 252, 4: -1, 5: 249, 6: -1, 8: 153, 9: 111, 10: -1, 12: 78, 13: -1, 14: 85, 15: 86, 16: 87, 17: 88, 18: 89, 19: 90, 20: 135, 21: 91, 22: -1, 23: 92, 24: 136, 25: 93, 26: 113, 27: 94, 28: 78, 29: 95, 30: 143, 31: 96, 32: 85, 33: 141, 34: 97, 35: 137, 36: 98, 37: 139, 38: 149, 39: -1, 40: 100, 41: 145, 42: 101, 44: 168, 45: 102, 46: 147, 47: 124, 48: 148, 49: 104, 50: 149, 51: 105, 52: 125, 53: 140, 54: 108, 55: 109, 56: 110, 57: 150, 58: 167, 59: 152, 60: 138, 62: -1, 63: 117, 65: 151, 66: 153, 68: 112, 70: 159, 71: 124, 72: 116, 73: -1, 74: 108, 75: 119, 76: 165, 77: 91, 80: 167, 81: 124, 82: 125, 83: 126, 84: 127, 85: 128, 86: 129, 87: 130, 88: 133, 89: 134, 90: 144, 103: 250, 122: 155, 126: 107, 127: -1}

def build_pattern(idxmap, codes):
    pat = bytearray()
    mask = bytearray()
    for c in sorted(codes):
        g = idxmap[c]
        if g < 0 or g > 65535:
            return (None, None)
        while len(pat) < c * 2:
            pat.append(0)
            mask.append(0)
        pat.append(g & 255)
        pat.append(g >> 8 & 255)
        mask.append(1)
        mask.append(1)
    return (bytes(pat), bytes(mask))

def match_at(buf, off, known, codes):
    ok = 0
    tot = 0
    for c in codes:
        g = known[c]
        if g < 0:
            continue
        tot += 1
        v = buf[off + c * 2] | buf[off + c * 2 + 1] << 8
        if v == g:
            ok += 1
    return (ok, tot)
patA = b'\x00\x00\x01\x00\x02\x00\x03\x00\x04\x00\x05\x00'
patA2 = b'\x00\x00\x01\x00\x02\x00\x03\x00\x04\x00\x05\x002\x00'
patB = bytes([85, 0, 86, 0, 87, 0, 88, 0, 89, 0, 90, 0])
codes_all = list(known.keys())

def scan(name, blob):
    res = []
    for pat in (patA, patA2, patB):
        start = 0
        while True:
            i = blob.find(pat, start)
            if i < 0:
                break
            ok, tot = match_at(blob, i - 28, known, codes_all)
            ok2, tot2 = match_at(blob, i - 28, known179, codes_all)
            if max(ok, ok2) >= 40 and tot > 0:
                res.append((name, i, ok, tot, ok2, tot2))
            start = i + 1
    return res
hits = []
for i in range(cd.count):
    off, decomp, comp = cd.entries[i]
    if decomp < 512 or decomp > 5000000:
        continue
    try:
        d = cd.data(i)
    except Exception:
        continue
    if len(d) < 512:
        continue
    r = scan('top%d' % i, d)
    if r:
        for x in r:
            print('HIT top entry', x)
            hits.append((i,) + x)
    if i % 200 == 0:
        print('scanning top', i, '/', cd.count)
print('top-level hits:', len(hits))
