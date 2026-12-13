raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_200f491768'))
import haruka_extract as hx
an = hx.load_addrnames(_ptp_config.value('input_3d298eb01f'))
vm = hx.load_varmap(_ptp_config.value('input_ef4ff1183b'))

def trace(blob):
    n = len(blob)
    out = []
    cur = []
    i = 0
    speaker = 0
    stride = 24

    def _addr(col):
        idx = stride * speaker + col
        return an[idx] if 0 <= idx < len(an) else None
    events = []
    while i < n:
        c = blob[i]
        if c == 32 and i + 2 <= n:
            rec = hx._text_record(blob, i, n)
            if rec is not None:
                t, j = rec
                if j + 3 <= n and blob[j] == 71:
                    events.append((i, 'SPKNAME', t))
                    i = j + 3
                    continue
                cur.append(t)
                events.append((i, 'TEXT', t))
                i = j
                continue
        if c == 37 and i + 3 <= n:
            nxt = hx._text_record(blob, i + 3, n)
            if cur or nxt is not None:
                vid = blob[i + 1] | blob[i + 2] << 8
                cur.append(vm.get(vid, '〓'))
                events.append((i, 'VAR', hex(vid)))
            i += 3
            continue
        if c == 93 and i + 3 <= n and (blob[i + 1] == 13) and (blob[i + 2] == 0):
            if i + 6 <= n and blob[i + 3] == 91:
                sp = blob[i + 4] - 21
                events.append((i, 'TAG-SPEAKER', sp))
                if 0 <= sp < 200:
                    speaker = sp
                i += 6
                if i + 3 <= n and blob[i] == 93 and (blob[i + 1] == 14):
                    i += 3
                    if i + 3 <= n and blob[i] == 91:
                        i += 3
                continue
            events.append((i, '5d0d-bare', None))
            i += 3
            continue
        if c == 93 and i + 3 <= n and (blob[i + 1] == 23) and (blob[i + 2] == 0):
            if i + 6 <= n and blob[i + 3] == 91 and (blob[i + 5] == 0):
                nm = _addr(blob[i + 4] - 21)
                events.append((i, '5d17-INS', nm))
                if nm:
                    cur.append(nm)
                i += 6
            else:
                events.append((i, '5d17-ALONE', None))
                cur.append('望美')
                i += 3
            continue
        if c == 91 and i + 3 <= n and (blob[i + 2] == 0):
            if i + 6 <= n and blob[i + 3] == 71:
                events.append((i, '5b-47skip', None))
                i += 3
                continue
            if i + 6 <= n and blob[i + 3] == 91:
                events.append((i, '5b-5bskip', None))
                i += 3
                continue
            nm = _addr(blob[i + 1] - 21)
            events.append((i, '5b-INS', nm))
            if nm:
                cur.append(nm)
            i += 3
            continue
        if c == 93 and i + 3 <= n and (blob[i + 2] == 0):
            if blob[i + 1] != 0:
                s = ''.join(cur).strip()
                s = s.replace('（望美）', '望美')
                if s and s != '〓' and (s not in an) and events and 'oi':
                    pass
                out.append((s, len(cur)))
                events.append((i, 'FLUSH', s[:30]))
                cur = []
            i += 3
            continue
        i += 1
    return events
d = open(_ptp_config.value('input_8d6098b5b0'), 'rb').read()
lo = 453120
hi = 453712
ev = trace(d[lo:hi])
base = lo
for e in ev:
    if e[0] + base >= 453344 or (e[2] and isinstance(e[2], str) and ('おい' in str(e[2]) or '白龍' in str(e[2]))):
        print(f'{e[0] + base:#x} {e[1]} {e[2]!r}')
