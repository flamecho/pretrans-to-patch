import re, sys, collections, json
HDR = re.compile(b'\\x03[0-9A-F]{20}\\x00[0-9A-F]{3},')
KNOWN = {'INIT', 'SCT', 'END', 'MES', 'SELECT', 'TITLE', 'JUMP', 'GOTO', 'SET', 'ADD', 'COMP', 'WAIT', 'ST', 'DISP', 'EV', 'BLEND', 'BG', 'BGM', 'SE', 'TEXT', 'WND', 'SCROLL', 'SS', 'QUAKE', 'WIPE', 'LOOP'}
CMDRE = re.compile(b'\\.([A-Za-z]{2,8})')

def cmd_lines(p):
    d = open(p, 'rb').read()
    d = HDR.sub(b'', d)
    out = []
    for ln in d.split(b'\r'):
        if not ln:
            continue
        for m in CMDRE.finditer(ln):
            if m.group(1).decode().upper() in KNOWN:
                cand = ln[m.start():]
                if re.search(b'[\\x00-\\x08\\x0b\\x0c\\x0e-\\x1f]', cand):
                    continue
                out.append(cand.decode('cp932', 'replace'))
                break
    return out

def parse(p):
    recs = []
    for l in cmd_lines(p):
        u = l.upper()
        if u.startswith('.MES '):
            parts = l.split(' ', 2)
            body = parts[2] if len(parts) > 2 else ''
            name = None
            m = re.match('^【([^】]*)】\\s*', body)
            if m:
                name = m.group(1)
                body = body[m.end():]
            body = body.replace(' ', '')
            recs.append(('mes', body, name))
        elif u.startswith('.TITLE '):
            parts = l.split(' ', 2)
            body = parts[2] if len(parts) > 2 else ''
            recs.append(('title', body.replace(' ', ''), None))
        elif u.startswith('.SELECT '):
            parts = l.split(' ', 2)
            body = parts[2] if len(parts) > 2 else ''
            for o in body.split(' '):
                if o:
                    recs.append(('opt', o, None))
    return recs
if __name__ == '__main__':
    for p in sys.argv[1:]:
        r = parse(p)
        names = collections.Counter((x[2] for x in r if x[2]))
        print('==', p, len(r))
        print('  kinds', collections.Counter((x[0] for x in r)))
        print('  names', names.most_common(8))
        dup = [k for k, v in collections.Counter((x[1] for x in r if x[0] == 'mes')).items() if v > 1]
        print('  dup mes', len(dup), dup[:2])
        empty = [x for x in r if x[0] == 'mes' and (not x[1])]
        print('  empty', len(empty))
        mid = [x for x in r if x[0] == 'mes' and '【' in x[1]]
        print('  中途【】', len(mid), [m[1][:40] for m in mid[:3]])
