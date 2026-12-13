raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, glob, os, collections, re

def msgs(b):
    o = 0
    out = []
    while o + 4 <= len(b):
        t, sz = struct.unpack_from('<HH', b, o)
        if sz < 4 or o + sz > len(b):
            break
        if t == 16:
            p = b[o + 4:o + sz]
            if len(p) > 16 and p[-1] == 0:
                e = len(p) - 1
                k = None
                for cand in range(8, e):
                    ln = struct.unpack_from('<H', p, cand)[0]
                    if cand + 2 + ln == e:
                        k = cand
                        break
                if k:
                    voice = p[14:p.index(b'\x00', 14)] if 14 < p.index(b'\x00', 16) else b''
                    nm = p[p.index(b'\x00', 12) + 1:k]
                    txt = p[k + 2:e]
                    out.append((t, voice, nm, txt))
        o += sz
    return out
fs = sorted(glob.glob(_ptp_config.value('input_5b222d90d6')))
cnt = 0
for f in fs[:1]:
    for t, v, nm, txt in msgs(open(f, 'rb').read()):
        print('%-16s | %-22s | %s' % (v.decode('cp932', 'replace'), nm.decode('cp932', 'replace'), txt.decode('cp932', 'replace')))
        cnt += 1
        if cnt > 16:
            break
