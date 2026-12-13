raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, numpy as np, sys
path = sys.argv[1] if len(sys.argv) > 1 else _ptp_config.value('input_a246e0181a')
head = open(path, 'rb').read(16)
u, count, uk = struct.unpack_from('<III', head, 4)
base = 16 + count * 4
et = open(path, 'rb').read(base + 12 * count)
ents = [struct.unpack_from('<III', et, base + 12 * i) for i in range(count)]
raw = open(path, 'rb').read()
arr = np.frombuffer(raw, dtype=np.uint8)

def find_all(pat):
    b = np.frombuffer(pat, dtype=np.uint8)
    idx = []
    n = len(b)
    m = np.ones(len(arr) - n + 1, dtype=bool)
    for j in range(n):
        m &= arr[j:j + len(arr) - n + 1] == b[j]
    return np.nonzero(m)[0]
CLOSE = b'\x1e\xf9\x07\x87L'
SYNC = b'\x1e\x8b\x05$"'
INS = b'\x1e\xcf\x02\x1e\n'
o_arr = np.array([e[0] for e in ents], dtype=np.int64)
e_arr = np.array([e[0] + e[2] for e in ents], dtype=np.int64)
counts = {}
for name, pat in (('close', CLOSE), ('sync', SYNC), ('ins', INS)):
    p = find_all(pat)
    c = np.zeros(count, dtype=np.int64)
    if len(p):
        idx = np.searchsorted(o_arr, p, side='right') - 1
        idx2 = np.clip(idx, 0, count - 1)
        ok = (p >= o_arr[idx2]) & (p < e_arr[idx2])
        np.add.at(c, idx2[ok], 1)
    counts[name] = c
    print(f'{name}: total={len(p)} entries_hit={int((c > 0).sum())}')
script = (counts['close'] > 0) | (counts['sync'] > 0) | (counts['ins'] > 0)
print('script-like entries:', int(script.sum()))
idx = np.nonzero(script)[0]
print('first 40 script entries:', idx[:40].tolist())
np.save(_ptp_config.value('input_9ebe0da4c5'), script)
np.save(_ptp_config.value('input_973741186b'), counts['close'])
print('entries close>0 & ins==0:', int(((counts['close'] > 0) & (counts['ins'] == 0)).sum()))
import collections
print('close count histogram:', collections.Counter(np.clip(counts['close'], 0, 20)).most_common())
