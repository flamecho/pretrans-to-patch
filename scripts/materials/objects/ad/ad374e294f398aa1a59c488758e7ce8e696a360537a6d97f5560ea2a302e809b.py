raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re, sys, os, difflib
sys.path.insert(0, _ptp_config.value('input_81c4e5045d'))
import extract
from build import segments, dedupe, BASE

def txts_blocks(d):
    out = []
    for m in re.finditer(b'TXTS', d):
        o = m.start()
        if o + 20 > len(d):
            continue
        tl = int.from_bytes(d[o + 12:o + 16], 'big')
        if tl == 0 or tl > 200000:
            continue
        out.append(d[o + 20:o + 20 + tl])
    return out

def quiz():
    d = open(BASE + 'quiz.dxr', 'rb').read()
    out = []
    for body in txts_blocks(d):
        for ln in body.decode('cp932', 'replace').split('\r'):
            ln = ln.strip()
            if ln and '？' in ln:
                out.append(ln)
    return out
lines = []
stat = []
for p in ['momate/DATA/CAST/SCRIPT.cxt', 'momate_a/DATA/CAST/SCRIPT.cxt']:
    segs = segments(BASE + p)
    drop = dedupe(segs)
    T = ['\n'.join((x[1] for x in s['recs'])) for s in segs]
    skip = {}
    for j in range(len(segs)):
        if j in drop:
            continue
        for i in range(j):
            if i in drop or not T[i] or (not T[j]):
                continue
            if abs(len(T[i]) - len(T[j])) > 60:
                continue
            r = difflib.SequenceMatcher(None, T[i], T[j]).ratio()
            if 0.9 <= r < 0.99:
                recA = [x[1] for x in segs[i]['recs']]
                recB = [x[1] for x in segs[j]['recs']]
                k = 0
                while k < len(recA) and k < len(recB) and (recA[k] == recB[k]):
                    k += 1
                skip[j] = k
                break
    n = 0
    for i, s in enumerate(segs):
        if i in drop:
            continue
        st = skip.get(i, 0)
        for kk, v in s['recs'][st:]:
            if not v:
                continue
            lines.append(v)
            n += 1
    stat.append((p, n, len(segs), sorted(drop), skip))
q = quiz()
lines += q
fixed = []
for i, l in enumerate(lines):
    if l.startswith('「') and l.count('「') > l.count('」'):
        fixed.append(i)
        lines[i] = l + '」'
out = _ptp_config.value('input_541ba7b031')
os.makedirs(os.path.dirname(out), exist_ok=True)
with open(out, 'w', encoding='utf-8-sig', newline='\n') as f:
    f.write('\n'.join(lines) + '\n')
print('stat', stat)
print('quiz', len(q), 'total', len(lines), 'quote fixed', fixed)
