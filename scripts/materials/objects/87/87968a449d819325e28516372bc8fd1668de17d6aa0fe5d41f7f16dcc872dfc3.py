raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, collections
import importlib.util
spec = importlib.util.spec_from_file_location('ce', _ptp_config.value('input_d0e8dcc4aa'))
ce = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ce)
c = ce.CDAR(_ptp_config.value('input_2919902691'))
stat = collections.Counter()
gapfeat = collections.Counter()
per_entry = []
for i in range(c.count):
    b = c.data(i)
    if len(b) < 8 or len(b) > 300000:
        continue
    recs = ce.find_records(b)
    if len(recs) < 2:
        continue
    nb = 0
    nmerge = 0
    for k in range(1, len(recs)):
        gap = b[recs[k - 1][1]:recs[k][0]]
        has_b = ce.BOUND in gap
        has_ins = ce.INS in gap
        if has_b:
            nb += 1
        else:
            nmerge += 1
            f = []
            if has_ins:
                f.append('INS')
            if b'\x1e\xc7\tGt\x1b' in gap:
                f.append('C7-1b')
            if b'\x17\x03\x1c' in gap:
                f.append('17-1c')
            if len(gap) <= 10:
                f.append('short%d' % len(gap))
            if len(gap) <= 30:
                f.append('med%d' % len(gap))
            gapfeat[','.join(f) or 'other'] += 1
    per_entry.append((i, len(recs), nb, nmerge))
print('total consecutive-pairs analyzed:', sum((1 for _ in per_entry)))
print('gap feature histogram (non-boundary pairs):')
for k, v in gapfeat.most_common(30):
    print(f'  {v:7d}  {k}')
zero = [x for x in per_entry if x[2] == 0]
print('entries with 0 boundary markers:', len(zero), 'of', len(per_entry))
print('  of those with >=10 records:', sum((1 for x in zero if x[1] >= 10)))
