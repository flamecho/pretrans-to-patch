raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, collections
msgs = pickle.load(open(_ptp_config.value('input_42f163f33a'), 'rb'))
mp = pickle.load(open(_ptp_config.value('input_d45a459fa1'), 'rb'))['mapping']
unk = collections.Counter()
occ = 0
for mid, b in msgs:
    m = 0
    while m < len(b):
        x = b[m]
        if 129 <= x <= 159 or 224 <= x <= 239:
            m += 2
            continue
        if x not in mp:
            unk[x] += 1
            occ += 1
        m += 1
print('distinct unknown single-byte codes:', len(unk))
print('total unknown occurrences:', occ)
print('codes:', ' '.join(('0x%02x' % c for c in sorted(unk))))
