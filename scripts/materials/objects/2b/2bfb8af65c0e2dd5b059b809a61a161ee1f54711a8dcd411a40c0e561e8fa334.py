raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, numpy as np
sys.path.insert(0, _ptp_config.value('input_bf071a7c28'))
from cdar import CDAR
cd = CDAR(_ptp_config.value('input_700128ac65'))

def decode_gxt(b):
    try:
        version, texCount, dataOffset, dataSize, p4c, p8c, z = struct.unpack_from('<IIIIIII', b, 4)
    except Exception:
        return []
    ents = []
    for i in range(texCount):
        try:
            dOff, dSize, palIdx, flags, typ, fmt, w, h, mip = struct.unpack_from('<IIIiiiHHB', b, 32 + 32 * i)
        except Exception:
            continue
        ents.append(dict(dOff=dOff, dSize=dSize, typ=typ & 4294967295, fmt=fmt & 4294967295, w=w, h=h))
    return ents

def analyze(b, e):
    fmt = e['fmt'] & 4278190080
    w, h = (e['w'], e['h'])
    if fmt == 2499805184:
        data = b[e['dOff']:e['dOff'] + w * h]
        if len(data) < w * h:
            return None
        idx = np.frombuffer(data, dtype=np.uint8)
    elif fmt == 2483027968:
        data = b[e['dOff']:e['dOff'] + w * h // 2]
        if len(data) < w * h // 2:
            return None
        arr = np.frombuffer(data, dtype=np.uint8)
        hi = arr >> 4
        lo = arr & 15
        inter = np.empty(arr.size * 2, dtype=np.uint8)
        inter[0::2] = hi
        inter[1::2] = lo
        idx = inter[:w * h]
    else:
        return None
    hist = np.bincount(idx, minlength=16) if idx.max() < 16 else np.bincount(idx >> 4, minlength=16)
    try:
        h2 = np.bincount(idx)
    except Exception:
        return None
    mode = int(np.argmax(h2))
    bgfrac = h2[mode] / len(idx)
    inkfrac = 1.0 - bgfrac
    idx2 = idx.reshape(h, w)
    rowink = (idx2 != mode).mean(axis=1)
    rowshaveink = (rowink > 0.01).mean()
    return dict(w=w, h=h, fmt=hex(fmt), mode=mode, inkfrac=round(inkfrac, 3), rowink=round(float(rowshaveink), 3))
results = []

def scan(name, b):
    ents = decode_gxt(b)
    for i, e in enumerate(ents):
        a = analyze(b, e)
        if not a:
            continue
        if a['w'] >= 48 and a['h'] >= 48 and (0.01 < a['inkfrac'] < 0.7) and (a['rowink'] > 0.4):
            results.append((name, i, a))
            print('CANDIDATE', name, 'tex', i, a)
for i in range(cd.count):
    try:
        d = cd.data(i)
    except Exception:
        continue
    if len(d) < 32:
        continue
    if d[:4] == b'CDAR':
        try:
            _, _, cnt, _ = struct.unpack_from('<4sIII', d, 0)
            eo = 16 + 4 * cnt + 15 & ~15
            raw = d[eo:eo + 12 * cnt]
            for j in range(cnt):
                o, ds, s = struct.unpack_from('<III', raw, 12 * j)
                blob = d[o:o + s]
                if len(blob) >= 2 and blob[0] == 120:
                    try:
                        blob = zlib.decompress(blob)
                    except Exception:
                        pass
                if blob[:4] == b'GXT\x00' or blob[:4] == b'GT1G' or (len(blob) > 4 and blob[4:8] == b'GXT\x00'):
                    scan('n%d.%d' % (i, j), blob)
        except Exception:
            pass
    elif d[:4] == b'GXT\x00' or d[:4] == b'GT1G':
        scan('top%d' % i, d)
print('=== CANDIDATES:', len(results))
for r in results:
    print(r)
