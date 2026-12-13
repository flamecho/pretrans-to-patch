raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, zlib, os, sys, collections, time
ISO = _ptp_config.value('input_b306a2cf8a')
BASE = 56256 * 2048
SIZE = 1028089856
OUT = _ptp_config.value('input_406c183547')
os.makedirs(OUT, exist_ok=True)
f = open(ISO, 'rb')
f.seek(BASE)
kind = collections.Counter()
n = 0
idx = 0
fails = 0
pos = 0
while pos + 12 <= SIZE:
    f.seek(BASE + pos)
    hdr = f.read(12)
    if len(hdr) < 12:
        break
    tag, comp, unc = struct.unpack('<III', hdr)
    ok = False
    if 0 < comp <= SIZE - pos - 12 and 0 < unc <= 64 * 1024 * 1024:
        f.seek(BASE + pos + 12)
        b = f.read(2)
        if len(b) == 2 and (120 << 8 | b[1]) % 31 == 0 and (b[0] == 120):
            ok = True
    if not ok:
        fails += 1
        pos += 2048
        continue
    f.seek(BASE + pos + 12)
    raw = f.read(comp)
    try:
        dec = zlib.decompress(raw)
    except Exception:
        fails += 1
        pos += 2048
        continue
    if len(dec) != unc:
        fails += 1
        pos += 2048
        continue
    n += 1
    m = dec[:4]
    kind[m] += 1
    if m in (b'DCVM', b'DCGP', b'DCFT', b'PACK'):
        fn = os.path.join(OUT, '%06d_%s.bin' % (idx, m.decode('latin1')))
        open(fn, 'wb').write(dec)
        idx += 1
    stride = 2048 * ((12 + comp + 2047) // 2048)
    pos += stride
print('entries', n, 'fails', fails, 'pos', hex(pos), 'size', hex(SIZE))
print(kind.most_common(12))
