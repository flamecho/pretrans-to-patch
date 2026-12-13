raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, collections, importlib.util, sys
spec = importlib.util.spec_from_file_location('ce', _ptp_config.value('input_01d892cbf7'))
ce = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ce)
c = ce.CDAR(_ptp_config.value('input_d46963b79f'))
mode = sys.argv[1]
n = 0
for i in range(c.count):
    b = c.data(i)
    if len(b) < 8 or len(b) > 300000:
        continue
    recs = ce.find_records(b)
    if not recs:
        continue
    nb = b.count(ce.BOUND)
    if mode == 'nobound' and nb == 0 and (2 <= len(recs) <= 8):
        n += 1
        if n > 25:
            continue
        print(f'--- entry {i} size={len(b)} recs={len(recs)} ---')
        for k, (s, e, t) in enumerate(recs):
            gap = b[recs[k - 1][1]:s] if k else b[:s]
            print(f'   [{k}] gap={len(gap)} {t[:60]!r}')
    if mode == 'plain' and nb > 0:
        for k in range(1, len(recs)):
            gap = b[recs[k - 1][1]:recs[k][0]]
            if not gap.startswith(ce.CLOSE) or ce.BOUND in gap or ce.INS in gap or (ce.CLOSE + b'\x1e\xc7\tGt' in gap):
                continue
            if len(gap) <= 8:
                continue
            n += 1
            if n > 25:
                continue
            print(f"plain_merge entry {i} pair {k} gap={len(gap)} hex={gap.hex(' ')[:80]}")
            print(f'    prev: {recs[k - 1][2][:50]!r}')
            print(f'    cur : {recs[k][2][:50]!r}')
