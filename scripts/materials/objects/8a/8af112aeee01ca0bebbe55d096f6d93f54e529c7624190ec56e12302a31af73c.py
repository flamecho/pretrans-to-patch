raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, collections, importlib.util, sys
spec = importlib.util.spec_from_file_location('ce', _ptp_config.value('input_cea15533aa'))
ce = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ce)
CLOSE = ce.CLOSE
C7CLOSE = CLOSE + b'\x1e\xc7\tGt'
M91 = b'\x1e\x91\x0b\xbd\xa0'
END = b'\x1e\xd3\x08\x90^'
INS = ce.INS
BOUND = ce.BOUND
c = ce.CDAR(_ptp_config.value('input_8661f09252'))
stat = collections.Counter()
examples = collections.defaultdict(list)
for i in range(c.count):
    b = c.data(i)
    if len(b) < 8 or len(b) > 300000:
        continue
    recs = ce.find_records(b)
    for k in range(1, len(recs)):
        gap = b[recs[k - 1][1]:recs[k][0]]
        prev_close = gap.startswith(CLOSE)
        seps = []
        if BOUND in gap:
            seps.append('BOUND')
        if C7CLOSE in gap:
            seps.append('C7')
        if M91 in gap:
            seps.append('M91')
        has_ins = INS in gap
        key = 'SEP:' + '+'.join(seps) if seps else 'NO-SEP'
        if has_ins:
            key += '|INS'
        if not prev_close:
            key += '|PREV-NOCLOSE'
        stat[key] += 1
        if len(examples[key]) < 6:
            examples[key].append((i, k, len(gap), recs[k - 1][2][:30], recs[k][2][:30]))
for k, v in stat.most_common(30):
    print(f'  {v:8d}  {k}')
print()
for k in ('SEP:M91|INS', 'SEP:BOUND|INS', 'NO-SEP|INS', 'NO-SEP'):
    print(f'---- {k} ----')
    for ex in examples[k]:
        print('   ', ex)
