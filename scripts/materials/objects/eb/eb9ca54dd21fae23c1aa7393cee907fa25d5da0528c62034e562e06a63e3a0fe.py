"""找出 >8MB 的重复文件（size + 首尾各 1MB 的部分哈希分组）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, hashlib, collections, sys
ROOT = _ptp_config.value('input_2915350fb6')
SKIP = ('待提取', _ptp_config.value('input_8bac8f6fa9'))
MIN = 8 * 1024 * 1024
CH = 1024 * 1024

def partial(p):
    h = hashlib.md5()
    sz = os.path.getsize(p)
    with open(p, 'rb') as f:
        h.update(f.read(CH))
        if sz > 2 * CH:
            f.seek(-CH, os.SEEK_END)
            h.update(f.read(CH))
    h.update(str(sz).encode())
    return h.hexdigest()
groups = collections.defaultdict(list)
for dp, dns, fns in os.walk(ROOT):
    dns[:] = [d for d in dns if d not in SKIP]
    for fn in fns:
        p = os.path.join(dp, fn)
        try:
            sz = os.path.getsize(p)
        except OSError:
            continue
        if sz < MIN:
            continue
        groups[partial(p)].append((sz, p))
dups = {k: v for k, v in groups.items() if len(v) > 1}
tot = 0
print('重复组数:', len(dups))
for k, v in sorted(dups.items(), key=lambda t: -t[1][0][0]):
    sz = v[0][0]
    tot += sz * (len(v) - 1)
    print('--- %.1f MB x%d' % (sz / 1048576, len(v)))
    for s, p in v:
        print('      ', p.replace(ROOT + '/', ''))
print()
print('可回收（若每组只留 1 份）: %.2f GB' % (tot / 1024 ** 3))
