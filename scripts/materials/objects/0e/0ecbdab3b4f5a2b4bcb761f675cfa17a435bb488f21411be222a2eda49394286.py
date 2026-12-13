import _ptp_source_config_e4007157ff as _ptp_config
import re, sys, difflib
sys.path.insert(0, _ptp_config.value('input_915db52b7a'))
import extract
BASE = _ptp_config.value('input_59e0201e8f')

def segments(p):
    lines = extract.cmd_lines(p)
    segs = []
    cur = {'recs': []}
    for l in lines:
        u = l.upper()
        if u.startswith('.SCT '):
            if cur['recs']:
                segs.append(cur)
            cur = {'recs': []}
        elif u.startswith('.MES '):
            parts = l.split(' ', 2)
            body = parts[2] if len(parts) > 2 else ''
            body = re.sub('^【[^】]*】\\s*', '', body).replace(' ', '')
            cur['recs'].append(('mes', body))
        elif u.startswith('.TITLE '):
            parts = l.split(' ', 2)
            cur['recs'].append(('title', (parts[2] if len(parts) > 2 else '').replace(' ', '')))
        elif u.startswith('.SELECT '):
            parts = l.split(' ', 2)
            body = parts[2] if len(parts) > 2 else ''
            for o in body.split(' '):
                if o:
                    cur['recs'].append(('opt', o))
    if cur['recs']:
        segs.append(cur)
    return segs

def dedupe(segs):
    txts = ['\n'.join((x[1] for x in s['recs'])) for s in segs]
    drop = set()
    for i in range(len(segs)):
        if i in drop:
            continue
        for j in range(i + 1, len(segs)):
            if j in drop or not txts[i] or (not txts[j]):
                continue
            if abs(len(txts[i]) - len(txts[j])) > 40:
                continue
            r = difflib.SequenceMatcher(None, txts[i], txts[j]).ratio()
            if r >= 0.99:
                drop.add(j)
    return drop

def quiz():
    d = open(BASE + 'quiz.dxr', 'rb').read()
    out = []
    for o, size, flags, tl, cnt, body in __import__('txts').txts(d):
        t = body.decode('cp932', 'replace')
        for ln in t.split('\r'):
            ln = ln.strip()
            if ln and '？' in ln:
                out.append(ln)
    return out
if __name__ == '__main__':
    for p in ['momate/DATA/CAST/SCRIPT.cxt', 'momate_a/DATA/CAST/SCRIPT.cxt']:
        segs = segments(BASE + p)
        drop = dedupe(segs)
        print(p, 'segs', len(segs), 'drop', sorted(drop))
        n = 0
        for i, s in enumerate(segs):
            if i in drop:
                continue
            n += len(s['recs'])
        print('  recs kept', n)
    q = quiz()
    print('quiz', len(q), q[:2])
