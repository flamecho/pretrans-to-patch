raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, difflib, collections
sys.path.insert(0, _ptp_config.value('input_4f5a0cfbff'))
import extract

def segments(p):
    lines = extract.cmd_lines(p)
    segs = []
    cur = {'sct': None, 'recs': []}
    for l in lines:
        u = l.upper()
        if u.startswith('.SCT '):
            if cur['recs']:
                segs.append(cur)
            cur = {'sct': l.strip(), 'recs': []}
        elif u.startswith('.MES '):
            parts = l.split(' ', 2)
            body = parts[2] if len(parts) > 2 else ''
            body = __import__('re').sub('^【[^】]*】\\s*', '', body).replace(' ', '')
            cur['recs'].append(body)
        elif u.startswith('.TITLE '):
            parts = l.split(' ', 2)
            cur['recs'].append('<<T>>' + (parts[2] if len(parts) > 2 else ''))
        elif u.startswith('.SELECT '):
            parts = l.split(' ', 2)
            cur['recs'].append('<<S>>' + (parts[2] if len(parts) > 2 else ''))
    if cur['recs']:
        segs.append(cur)
    return segs
for p in sys.argv[1:]:
    segs = segments(p)
    print('====', p, 'segs', len(segs))
    txts = ['\n'.join(s['recs']) for s in segs]
    used = set()
    groups = []
    for i in range(len(segs)):
        if i in used:
            continue
        g = [i]
        for j in range(i + 1, len(segs)):
            if j in used:
                continue
            if not txts[i] or not txts[j]:
                continue
            r = difflib.SequenceMatcher(None, txts[i], txts[j]).quick_ratio()
            if r > 0.95:
                r2 = difflib.SequenceMatcher(None, txts[i], txts[j]).ratio()
                if r2 > 0.85:
                    g.append(j)
                    used.add(j)
        used.add(i)
        if len(g) > 1:
            groups.append(g)
    print('  dup groups', len(groups))
    for g in groups[:10]:
        print('   ', g, [len(segs[k]['recs']) for k in g], repr(txts[g[0]][:50]))
