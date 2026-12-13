raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, importlib.util, sys
spec = importlib.util.spec_from_file_location('ce', _ptp_config.value('input_bdc7e5575c'))
ce = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ce)
c = ce.CDAR(_ptp_config.value('input_33a5fccfb9'))
TARGETS = [524748130, 91554391, 100729395, 100270728, 189334318, 496305543, 494273902, 705496764, 983893818, 1115818055, 232195078, 855770485, 50464257, 2634155381, 50464328]
found = {t: [] for t in TARGETS}
for i in range(c.count):
    b = c.data(i)
    if len(b) < 8 or len(b) > 300000:
        continue
    if ce.INS not in b:
        continue
    recs = ce.find_records(b)
    pos = 0
    while True:
        k = b.find(ce.INS, pos)
        if k < 0:
            break
        p = k + len(ce.INS)
        vals = []
        while p + 5 <= len(b) and b[p] in (2, 30):
            op = b[p]
            v = struct.unpack_from('<I', b, p + 1)[0]
            vals.append((op, v))
            p += 5
        for op, v in vals:
            if v in found and len(found[v]) < 4:
                prev = None
                nxt = None
                for s, e, t in recs:
                    if e <= k:
                        prev = t
                    elif s >= p and nxt is None:
                        nxt = t
                found[v].append((i, prev, nxt))
        pos = max(p, k + 1)
for t in TARGETS:
    print(f'===== 0x{t:08x} ({len(found[t])}) =====')
    for i, prev, nxt in found[t]:
        print(f'   entry {i}  prev={prev!r}  next={nxt!r}')
