raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, collections, importlib.util, sys
spec = importlib.util.spec_from_file_location('ce', _ptp_config.value('input_49170e9853'))
ce = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ce)
CLOSE = ce.CLOSE
C7 = b'\x1e\xc7\tGt'
C7CLOSE = CLOSE + C7
c = ce.CDAR(_ptp_config.value('input_fafea328f7'))
target = int(sys.argv[1]) if len(sys.argv) > 1 else None
if target is not None:
    b = c.data(target)
    recs = ce.find_records(b)
    print(f'entry {target} size={len(b)} recs={len(recs)}')
    for k in range(1, len(recs)):
        gap = b[recs[k - 1][1]:recs[k][0]]
        bd = 'B' if ce.BOUND in gap else '.'
        ins = 'I' if ce.INS in gap else '.'
        c7 = 'C' if C7CLOSE in gap else 'c' if C7 in gap else '.'
        cl = 'L' if gap.startswith(CLOSE) else '.'
        print(f'  {k:3d} gap={len(gap):4d} {bd}{ins}{c7}{cl}  {recs[k][2][:40]!r}')
else:
    stat = collections.Counter()
    for i in range(c.count):
        b = c.data(i)
        if len(b) < 8 or len(b) > 300000:
            continue
        recs = ce.find_records(b)
        for k in range(1, len(recs)):
            gap = b[recs[k - 1][1]:recs[k][0]]
            prev_close = gap.startswith(CLOSE)
            if not prev_close:
                stat['prev_not_close'] += 1
                continue
            has_b = ce.BOUND in gap
            has_ins = ce.INS in gap
            has_c7 = C7CLOSE in gap
            if has_b:
                stat['bound'] += 1
            elif has_ins:
                stat['ins'] += 1
            elif has_c7:
                stat['c7close'] += 1
            else:
                stat['plain_merge'] += 1
                stat['  len<=8: %d' % (0 if len(gap) <= 8 else 1)] += 1
    for k, v in sorted(stat.items()):
        print(f'  {v:8d}  {k}')
