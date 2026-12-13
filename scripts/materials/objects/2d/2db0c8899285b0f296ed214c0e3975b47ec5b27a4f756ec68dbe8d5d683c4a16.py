raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle
msgs = pickle.load(open('h1_msgs.pkl', 'rb'))
mp = pickle.load(open('h1_mapH.pkl', 'rb'))['mapping']
EXPECT = _ptp_config.value('expect_5bfd1a3de4')

def dump(idx):
    mid, b = msgs[idx]
    print('=== idx %d (id %d) ===' % (idx, mid))
    print('EXP:', EXPECT[idx])
    m = 0
    out = []
    while m < len(b):
        x = b[m]
        if 129 <= x <= 159 or 224 <= x <= 239:
            two = b[m:m + 2]
            try:
                ch = two.decode('cp932')
            except:
                ch = '?'
            out.append('%s(k)' % ch)
            m += 2
        else:
            out.append('%02x=%s' % (x, mp.get(x, '?')))
            m += 1
    print('RAW:', ' '.join(out))
for idx in range(7, 16):
    dump(idx)
