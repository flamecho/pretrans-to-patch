raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, numpy as np, sys, collections
path = _ptp_config.value('input_16ddd6cb73')
head = open(path, 'rb').read(16)
unk1, count, unk2 = struct.unpack_from('<III', head, 4)
base = 16 + count * 4
et = open(path, 'rb').read(base + 12 * count)
ents = [struct.unpack_from('<III', et, base + 12 * i) for i in range(count)]
print('count', count, 'base', hex(base))
d = np.memmap(path, dtype=np.uint8, mode='r')
lead = (d >= 129) & (d <= 159) | (d >= 224) & (d <= 252)
rows = []
for i, (o, ds, s) in enumerate(ents):
    if s == 0:
        rows.append((0, i, o, s))
        continue
    jc = int(np.count_nonzero(lead[o:o + s]))
    rows.append((jc, i, o, s))
rows.sort(reverse=True)
print('top entries by SJIS-lead density:')
for jc, i, o, s in rows[:40]:
    print(f'entry {i:5d} off={o:#010x} size={s:10d} jpbytes={jc:8d}')
print('entries jp>0:', sum((1 for r in rows if r[0] > 0)), '/', count)
for th in (50, 200, 1000, 5000, 20000):
    print(f'  jp>={th}:', sum((1 for r in rows if r[0] >= th)))
