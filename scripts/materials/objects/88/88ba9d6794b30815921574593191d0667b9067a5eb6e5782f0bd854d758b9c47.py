raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import pickle
msgs = pickle.load(open('h1_msgs.pkl', 'rb'))
mp = pickle.load(open('h1_mapH.pkl', 'rb'))['mapping']

def dec(b):
    o = []
    m = 0
    while m < len(b):
        x = b[m]
        if 129 <= x <= 159 or 224 <= x <= 239:
            if m + 1 < len(b):
                try:
                    o.append(b[m:m + 2].decode('cp932'))
                except:
                    o.append('�')
                m += 2
                continue
            o.append('�')
            m += 1
            continue
        o.append(mp.get(x, '[%02x]' % x))
        m += 1
    return ''.join(o)
for idx in range(7, 16):
    mid, b = msgs[idx]
    print('[%d] %s' % (idx, dec(b)))
