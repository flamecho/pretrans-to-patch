raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, collections
runs = json.load(open(_ptp_config.value('input_f967a73c3c')))
freq = collections.Counter()
for r in runs:
    b = bytes.fromhex(r['b'])
    for i in range(0, len(b) - 1, 2):
        if b[i] == 10:
            continue
        freq[b[i:i + 2]] += 1
codes = sorted(freq)
print('distinct codes:', len(codes))
print('min/max:', codes[0].hex(), codes[-1].hex())
u16 = sorted((int.from_bytes(c, 'big') for c in codes))
runsA = []
s = u16[0]
p = u16[0]
for v in u16[1:]:
    if v == p + 1:
        p = v
    else:
        runsA.append((s, p))
        s = v
        p = v
runsA.append((s, p))
print('num consecutive runs:', len(runsA))
print('longest runs:', sorted(runsA, key=lambda x: x[1] - x[0], reverse=True)[:12])
print('run length hist:', collections.Counter((b - a + 1 for a, b in runsA)).most_common(10))
leads = collections.Counter((c[0] for c in codes))
print('leads:', {hex(k): v for k, v in sorted(leads.items())})
for ld in sorted(leads):
    ts = [c[1] for c in codes if c[0] == ld]
    print(f'lead {ld:#04x}: n={leads[ld]} trail {min(ts):#04x}-{max(ts):#04x}')
