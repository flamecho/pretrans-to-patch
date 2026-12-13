raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, collections
msgs = json.load(open(_ptp_config.value('input_f3e95ca8da')))
grams = collections.defaultdict(collections.Counter)
for m in msgs:
    seq = [c for c in m if c != '0a']
    for n in (2, 3, 4, 5, 6):
        for i in range(len(seq) - n + 1):
            g = tuple(seq[i:i + n])
            grams[n][g] += 1
for n in (2, 3, 4):
    print(f'=== top {n}-grams ===')
    for g, c in grams[n].most_common(15):
        print(' ', ' '.join(g), c)
