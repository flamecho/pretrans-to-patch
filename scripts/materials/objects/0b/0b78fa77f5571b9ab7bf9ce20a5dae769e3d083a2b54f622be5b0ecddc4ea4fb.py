raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import zlib
b = open(_ptp_config.value('input_39b5c4afac'), 'rb').read()
out = []
i = 0
n = len(b)
while True:
    i = b.find(b'x\xda', i)
    if i < 0:
        break
    try:
        d = zlib.decompressobj()
        data = d.decompress(b[i:])
        if len(data) > 32:
            out.append((i, len(data), data))
    except Exception:
        pass
    i += 1
print('streams:', len(out))
tot = sum((len(d) for _, _, d in out))
print('total decompressed:', tot)
import collections
kinds = collections.Counter()
for i, n, d in out[:200]:
    kinds[d[:4].hex()] += 1
print(kinds.most_common(10))
for i, n, d in out[:10]:
    s16 = d.decode('utf-16-le', errors='ignore')
    pua = sum((1 for ch in s16 if '\ue000' <= ch <= '\uf8ff'))
    kan = sum((1 for ch in s16 if '一' <= ch <= '鿿'))
    print(f'@{i:#x}: {n}B pua {pua} kanji {kan} head {d[:16].hex()}')
