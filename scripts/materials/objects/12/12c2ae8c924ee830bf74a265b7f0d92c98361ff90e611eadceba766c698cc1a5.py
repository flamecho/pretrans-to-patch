raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, numpy as np
path = _ptp_config.value('input_40259ab7e0')
head = open(path, 'rb').read(16)
unk1, count, unk2 = struct.unpack_from('<III', head, 4)
base = 16 + count * 4
et = open(path, 'rb').read(base + 12 * count)
ents = [struct.unpack_from('<III', et, base + 12 * i) for i in range(count)]
raw = open(path, 'rb').read()
arr = np.frombuffer(raw, dtype=np.uint8)
N = len(arr)
print('file bytes', N)
pos = np.nonzero(arr == 4)[0]
pos = pos[pos + 3 + 1 < N]
ln = arr[pos + 1].astype(np.int32) | arr[pos + 2].astype(np.int32) << 8
ok_len = (ln >= 1) & (ln <= 800)
pos = pos[ok_len]
ln = ln[ok_len]
end = pos + 3 + ln
inb = end <= N
pos = pos[inb]
ln = ln[inb]
end = end[inb]
term_ok = arr[end - 1] == 0
pos = pos[term_ok]
ln = ln[term_ok]
end = end[term_ok]
print('candidate text records:', len(pos))
o_arr = np.array([e[0] for e in ents], dtype=np.int64)
s_arr = np.array([e[0] + e[2] for e in ents], dtype=np.int64)
import bisect
counts = np.zeros(count, dtype=np.int64)
idx = np.searchsorted(o_arr, pos, side='right') - 1
valid = idx >= 0
idx2 = np.clip(idx, 0, count - 1)
inside = (pos >= o_arr[idx2]) & (pos < s_arr[idx2])
print('records inside entries:', inside.sum(), 'outside:', (~inside).sum())
np.add.at(counts, idx2[inside], 1)
order = np.argsort(-counts)
print('top entries by 04-record count:')
for i in order[:40]:
    if counts[i] == 0:
        break
    o, ds, s = ents[i]
    print(f'entry {i:5d} off={o:#010x} size={s:10d} recs={counts[i]}')
print('entries with recs>0:', int((counts > 0).sum()))
for th in (10, 100, 1000, 5000):
    print(f'  recs>={th}:', int((counts >= th).sum()))
np.save(_ptp_config.value('input_dd84eedb5d'), counts)
