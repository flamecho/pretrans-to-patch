"""Determine how many parameter bytes follow 0x76 by LM scoring."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, math, collections
import numpy as np
mp = pickle.load(open(_ptp_config.value('input_3aaabdd713'), 'rb'))['mapping']
D = pickle.load(open(_ptp_config.value('input_c7e15a168d'), 'rb'))
FLOOR = D['FLOOR']
bi = dict(D['logbi_keys'])
blob = open(_ptp_config.value('input_899d0cd52d'), 'rb').read()
n = len(blob)
CTRL = set(b'\x07v|w\x0b\x00\xff')

def is_text_byte(x):
    if x in CTRL:
        return False
    if 129 <= x <= 159 or 224 <= x <= 239:
        return True
    return x in mp

def toks(b):
    o = []
    m = 0
    while m < len(b):
        x = b[m]
        if 129 <= x <= 159 or 224 <= x <= 239:
            if m + 1 < len(b):
                try:
                    o.append(b[m:m + 2].decode('cp932'))
                except:
                    pass
                m += 2
                continue
        o.append(mp.get(x, None))
        m += 1
    return [c for c in o if c]

def score(blocks):
    s = 0.0
    for b in blocks:
        ts = toks(b)
        for a, c in zip(ts, ts[1:]):
            s += bi.get((a, c), FLOOR)
    return s
for k in (0, 1, 2, 3, 4):
    blocks = []
    i = 0
    while i < n - 3:
        if blob[i] == 118:
            j = i + 1 + k
            out = bytearray()
            p = j
            while p < n:
                x = blob[p]
                if not is_text_byte(x):
                    break
                if 129 <= x <= 159 or 224 <= x <= 239:
                    out += blob[p:p + 2]
                    p += 2
                else:
                    out.append(x)
                    p += 1
                if len(out) > 400:
                    break
            if len(out) >= 3:
                blocks.append(bytes(out))
            i = p if p > i else i + 1
            continue
        i += 1
    sc = score(blocks) / max(1, sum((len(b) for b in blocks)))
    print('skip=%d blocks=%d bytes=%d avg_lm=%.3f' % (k, len(blocks), sum((len(b) for b in blocks)), sc), flush=True)
