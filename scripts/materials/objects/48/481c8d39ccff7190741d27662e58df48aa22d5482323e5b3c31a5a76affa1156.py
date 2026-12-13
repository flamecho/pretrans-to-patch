raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import io, difflib
p = _ptp_config.value('input_6f943d81de')
lines = io.open(p, encoding='utf-8-sig').read().split('\n')
pairs = []
for i in range(len(lines) - 1):
    a, b = (lines[i], lines[i + 1])
    if len(a) < 6 or len(b) < 6:
        continue
    r = difflib.SequenceMatcher(None, a, b).ratio()
    if r >= 0.82 and a != b:
        pairs.append((i + 1, round(r, 2), a, b))
print('near-dup adjacent pairs:', len(pairs))
for n, r, a, b in pairs[:40]:
    print(f'{n} [{r}] {a}')
    print(f'         {b}')
