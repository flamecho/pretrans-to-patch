raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, struct, collections
root = _ptp_config.value('input_0fdf57ac7b')
ids = collections.Counter()
ctx = collections.defaultdict(list)
for f in sorted(os.listdir(root)):
    d = open(os.path.join(root, f), 'rb').read()
    i = 0
    n = len(d)
    prev = ''
    while i < n - 5:
        if d[i] == 8:
            L = struct.unpack_from('<I', d, i + 1)[0]
            if 0 < L <= 8000 and i + 5 + L <= n:
                t = d[i + 5:i + 5 + L]
                try:
                    s = t.decode('cp932')
                except:
                    s = None
                if s and all((32 <= ord(c) < 127 for c in s)) and ('.' in s) and (' ' not in s):
                    ids[s] += 1
                    if len(ctx[s]) < 2:
                        ctx[s].append((f, prev))
                prev = s if s else prev
                i += 5 + L
                continue
        i += 1
print('identifier-like records:')
for k, v in ids.most_common(40):
    print(f'  {v:6d}  {k!r}   ctx: {ctx[k]}')
