raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, importlib.util, collections
spec = importlib.util.spec_from_file_location('ce', _ptp_config.value('input_1d4ed94f51'))
ce = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ce)
LEN = {2: 5, 30: 5, 7: 3, 23: 6, 27: 4}

def walk(b):
    """返回 (text_records, unknown_ops)"""
    out = []
    unk = collections.Counter()
    i = 0
    n = len(b)
    while i < n:
        x = b[i]
        if x == 4:
            r = ce.valid_record(b, i)
            if r:
                out.append(r)
                i = r[1]
                continue
            unk['bad04'] += 1
            i += 1
            continue
        L = LEN.get(x)
        if L:
            i += L
        else:
            unk[x] += 1
            i += 1
    return (out, unk)
c = ce.CDAR(_ptp_config.value('input_e352c493eb'))
unk_all = collections.Counter()
mismatch = 0
tot_w = tot_s = 0
samples = []
for i in range(c.count):
    b = c.data(i)
    if len(b) < 8 or len(b) > 300000:
        continue
    w, unk = walk(b)
    s = ce.find_records(b)
    tot_w += len(w)
    tot_s += len(s)
    unk_all.update(unk)
    if len(w) != len(s):
        mismatch += 1
        if len(samples) < 12:
            samples.append((i, len(b), len(w), len(s)))
print('entries walked mismatch:', mismatch)
print('total walker recs:', tot_w, ' scanner recs:', tot_s)
print('unknown op histogram:')
for k, v in unk_all.most_common(30):
    print(f'  0x{k:02x} : {v}')
print('mismatch samples (entry,size,walk,scan):', samples)
