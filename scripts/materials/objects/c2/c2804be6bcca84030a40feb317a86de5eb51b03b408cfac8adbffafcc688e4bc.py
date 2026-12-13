raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, struct, collections
sys.path.insert(0, _ptp_config.value('input_546213b1ec'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_d2e6f4ca0f'))

def survey(idx):
    raw = c.raw(idx)
    data = zlib.decompress(raw) if raw[0] == 120 else raw
    cnt = struct.unpack_from('<I', data, 8)[0]
    ent_off = 16 + 4 * cnt + 15 & ~15
    print(f'=== entry {idx}: count {cnt}, ent_off {ent_off:#x}')
    valid = 0
    zlibc = 0
    for i in range(cnt):
        o, ds, s = struct.unpack_from('<III', data, ent_off + 12 * i)
        if o + s <= len(data) and 0 < s < 3000000:
            valid += 1
            if data[o:o + 1] == b'x':
                zlibc += 1
    print(f'  12B rows valid {valid}/{cnt}, zlib {zlibc}')
    for i in range(min(cnt, 5)):
        o, ds, s = struct.unpack_from('<III', data, ent_off + 12 * i)
        b = data[o:o + s]
        if b[:1] == b'x':
            try:
                b = zlib.decompress(b)
            except:
                pass
        s16 = b.decode('utf-16-le', errors='ignore')
        pua = sum((1 for ch in s16 if '\ue000' <= ch <= '\uf8ff'))
        kan = sum((1 for ch in s16 if '一' <= ch <= '鿿'))
        print(f'  sub{i}: {len(b)}B head {b[:8].hex()} pua {pua} kanji {kan} utf16head {s16[:30]!r}')
for idx in (1578, 45, 1544, 2392, 927, 1628, 1154):
    survey(idx)
