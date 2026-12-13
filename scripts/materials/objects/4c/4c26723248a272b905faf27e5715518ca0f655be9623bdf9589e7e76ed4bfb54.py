raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, struct
root = _ptp_config.value('input_63de08d3f0')
k = '意地悪言っちゃダメよ、'.encode('cp932')
for f in sorted(os.listdir(root)):
    d = open(os.path.join(root, f), 'rb').read()
    i = d.find(k)
    if i < 0:
        continue
    h = d.rfind(b'\x08', i - 5, i)
    heads = []
    p = 0
    recs = []
    while p < len(d) - 5:
        if d[p] == 8:
            L = struct.unpack_from('<I', d, p + 1)[0]
            if 0 < L <= 8000 and p + 5 + L <= len(d):
                t = d[p + 5:p + 5 + L].decode('cp932', errors='replace')
                recs.append((p, t))
                p += 5 + L
                continue
        p += 1
    idx = [n for n, (pp, t) in enumerate(recs) if pp == h][0]
    for n, (pp, t) in enumerate(recs):
        if idx - 12 <= n <= idx + 6:
            mark = ' <<<' if n == idx else ''
            print(f'{n:4d} {pp:#07x} {t!r}{mark}')
    break
