raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, collections, importlib.util
spec = importlib.util.spec_from_file_location('ce', _ptp_config.value('input_7f6862da9f'))
ce = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ce)
CLOSE = ce.CLOSE
C7 = b'\x1e\xc7\tGt'
c = ce.CDAR(_ptp_config.value('input_4f38de8c41'))
stat = collections.Counter()
for i in range(c.count):
    b = c.data(i)
    if len(b) < 8 or len(b) > 300000:
        continue
    recs = ce.find_records(b)
    if len(recs) < 2:
        continue
    for k in range(1, len(recs)):
        gap = b[recs[k - 1][1]:recs[k][0]]
        has_b = ce.BOUND in gap
        has_ins = ce.INS in gap
        has_c7 = C7 in gap
        has_c7close = CLOSE + C7 in gap
        if not has_b and (not has_ins):
            stat['no_bound_no_ins'] += 1
            if has_c7close:
                stat['  ...with CLOSE+C7'] += 1
            elif has_c7:
                stat['  ...with C7'] += 1
            else:
                stat['  ...no C7 either'] += 1
        if not has_b and has_ins:
            stat['no_bound_with_ins'] += 1
            if has_c7:
                stat['  ...also C7'] += 1
        if has_b:
            stat['has_bound'] += 1
            if has_ins:
                stat['  ...also INS'] += 1
for k, v in stat.most_common():
    print(f'  {v:7d}  {k}')
