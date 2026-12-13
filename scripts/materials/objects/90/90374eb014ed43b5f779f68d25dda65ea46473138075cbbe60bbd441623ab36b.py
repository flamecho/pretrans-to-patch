raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, collections
runs = json.load(open(_ptp_config.value('input_07a9ae49df')))
codes = collections.Counter()
for r in runs:
    b = bytes.fromhex(r['b'])
    for i in range(0, len(b) - 1, 2):
        if 129 <= b[i] <= 143:
            codes[b[i:i + 2]] += 1
print('real codes:', len(codes))
by = collections.defaultdict(list)
for (lead, trail), n in codes.items():
    by[lead].append((trail, n))
for lead in sorted(by):
    ts = sorted((t for t, _ in by[lead]))
    ranges = []
    s = ts[0]
    p = ts[0]
    for t in ts[1:]:
        if t == p + 1:
            p = t
        else:
            ranges.append((s, p))
            s = t
            p = t
    ranges.append((s, p))
    print(f'lead {lead:#04x}: {len(ts)} trails, ranges:', [(hex(a), hex(b)) for a, b in ranges])
