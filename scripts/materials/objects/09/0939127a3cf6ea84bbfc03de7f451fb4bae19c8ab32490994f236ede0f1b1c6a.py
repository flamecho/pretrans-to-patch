raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, zlib, os
d = open(_ptp_config.value('input_9ef62d4cf1'), 'rb').read()
N = len(d)
ent_off = 10864
ents = []
i = 0
while True:
    o = ent_off + 12 * i
    if o + 12 > N:
        break
    off, ds, s = struct.unpack_from('<III', d, o)
    if off + s > N or s == 0 or s > 3000000 or (d[off:off + 1] != b'x'):
        break
    ents.append((off, ds, s))
    i += 1
print('entries:', len(ents))
os.makedirs(_ptp_config.value('input_2bcd07853d'), exist_ok=True)
rows = []
for i, (off, ds, s) in enumerate(ents):
    try:
        b = zlib.decompress(d[off:off + s])
    except Exception as e:
        print('decomp fail', i, e)
        continue
    open(f"{_ptp_config.value('input_025527fc0d')}{i:03d}.bin", 'wb').write(b)
    s16 = b.decode('utf-16-le', errors='ignore')
    pua = sum((1 for ch in s16 if '\ue000' <= ch <= '\uf8ff'))
    kana = sum((1 for ch in s16 if '\u3040' <= ch <= 'ヿ'))
    kan = sum((1 for ch in s16 if '一' <= ch <= '鿿'))
    rows.append((i, len(b), len(s16), pua, kana, kan))
print('total:', len(rows))
rows.sort(key=lambda r: -r[3])
print('top by PUA:')
for i, sz, n, pua, kana, kan in rows[:15]:
    print(f'  {i:03d}: {sz}B chars {n} pua {pua} kana {kana} kanji {kan}')
