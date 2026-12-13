"""Refine block boundaries: text = run of (known code | SJIS) after 76+2,
   stopping at the first byte that is neither."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, collections, math, sys
import numpy as np
mp = pickle.load(open(_ptp_config.value('input_f9ec3de79e'), 'rb'))['mapping']
blob = open(_ptp_config.value('input_db3d0949a5'), 'rb').read()
n = len(blob)
CTRL = set(b'\x07v|w\x0b\x00\xff')

def is_text_byte(x):
    if x in CTRL:
        return False
    if 129 <= x <= 159 or 224 <= x <= 239:
        return True
    return x in mp
blocks = []
i = 0
while i < n - 3:
    if blob[i] == 118:
        j = i + 2
        k = j
        out = bytearray()
        while k < n:
            x = blob[k]
            if not is_text_byte(x):
                break
            if 129 <= x <= 159 or 224 <= x <= 239:
                out += blob[k:k + 2]
                k += 2
            else:
                out.append(x)
                k += 1
            if len(out) > 400:
                break
        if len(out) >= 2:
            blocks.append(bytes(out))
        i = k if k > i else i + 1
        continue
    i += 1
print('refined blocks', len(blocks), 'bytes', sum((len(b) for b in blocks)))
pickle.dump(blocks, open(_ptp_config.value('input_124d93f1bd'), 'wb'), -1)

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
                    o.append('?')
                m += 2
                continue
        o.append(mp.get(x, '[%02x]' % x))
        m += 1
    return ''.join(o)
for b in blocks[:6] + blocks[400:410] + blocks[6000:6010]:
    print(repr(dec(b)))
