raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, json, collections
runs = json.load(open(_ptp_config.value('input_1719a424a3')))
freq = collections.Counter()
for r in runs:
    b = bytes.fromhex(r['b'])
    for i in range(0, len(b) - 1, 2):
        if b[i] == 10:
            continue
        freq[b[i:i + 2]] += 1
top = set((c for c, n in freq.items() if n >= 200))
print('very frequent codes:', len(top))
root = _ptp_config.value('input_aff86c1df4')
best = []
for dp, dn, fn in os.walk(root):
    for f in fn:
        p = os.path.join(dp, f)
        try:
            sz = os.path.getsize(p)
        except:
            continue
        if sz < 100 or sz > 2000000:
            continue
        d = open(p, 'rb').read()
        hit = 0
        for c in top:
            hit += d.count(c)
        dens = hit / (len(d) / 2)
        if hit > 300:
            best.append((dens, hit, f, p, sz))
best.sort(reverse=True)
for dens, hit, f, p, sz in best[:15]:
    print(f'density {dens:.2f} hits {hit} {f} {sz}B')
