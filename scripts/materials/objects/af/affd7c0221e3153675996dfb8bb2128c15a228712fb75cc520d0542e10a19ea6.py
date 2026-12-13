raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, struct
sys.path.insert(0, _ptp_config.value('input_671f1c11bf'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_6fff05b05d'))

def survey(idx):
    raw = c.raw(idx)
    data = zlib.decompress(raw) if raw[0] == 120 else raw
    cnt = struct.unpack_from('<I', data, 8)[0]
    ent_off = 16 + 4 * cnt + 15 & ~15
    print(f'=== entry {idx}: count {cnt}')
    for i in range(cnt):
        o, ds, s = struct.unpack_from('<III', data, ent_off + 12 * i)
        b = data[o:o + s]
        kind = 'zlib' if b[:1] == b'x' else 'raw'
        if b[:1] == b'x':
            try:
                b = zlib.decompress(b)
            except Exception as e:
                pass
        s16 = b.decode('utf-16-le', errors='ignore')
        pua = sum((1 for ch in s16 if '\ue000' <= ch <= '\uf8ff'))
        kan = sum((1 for ch in s16 if '一' <= ch <= '鿿'))
        kana = sum((1 for ch in s16 if '\u3040' <= ch <= 'ヿ'))
        print(f'  sub{i}: raw {s}B -> {len(b)}B [{kind}] head {b[:8].hex()} pua {pua} kana {kana} kanji {kan}')
for idx in (88, 166):
    survey(idx)
