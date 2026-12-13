raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import io, difflib
for tag, p in (('ORG', _ptp_config.value('input_4a0e0c19b6')), ('PK', _ptp_config.value('input_16949fd18b'))):
    lines = io.open(p, encoding='utf-8-sig').read().split('\n')
    name_pairs = []
    allpairs = 0
    for i in range(len(lines) - 1):
        a, b = (lines[i], lines[i + 1])
        if len(a) < 6 or len(b) < 6:
            continue
        r = difflib.SequenceMatcher(None, a, b).ratio()
        if r >= 0.8 and a != b:
            allpairs += 1
            if '高塚' in a or '梓' in a or '高塚' in b or ('梓' in b):
                name_pairs.append((i + 1, round(r, 2), a, b))
    print(f'=== {tag}: near-dup adj pairs={allpairs}, 其中含默认名={len(name_pairs)} ===')
    for n, r, a, b in name_pairs:
        print(f'{n} [{r}] {a}')
        print(f'         {b}')
    print()
