# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
import os, re, glob, sys
TB_RE = re.compile('\\[tb_start_text[^\\]]*\\]')
TB_END = '[_tb_end_text]'
RUBY_RE = re.compile('\\[ruby[^\\]]*\\]')
TAG_RE = re.compile('\\[[^\\]]*\\]')
GLINK_RE = re.compile('\\[glink\\b[^]]*\\]')
SPEAKER_RE = re.compile('^#(.+)$')

def strip_tags(s):
    s = RUBY_RE.sub('', s)
    s = TAG_RE.sub('', s)
    return s
DEBUG_LINE = re.compile('[A-Za-z_]\\w*\\s*=\\s*[\\w.+\\-]+$')

def pages_of_session(session):
    """Return list of boxes; each box is a list of [r]-segment strings."""
    lines = []
    for ln in session.split('\n'):
        st = ln.strip()
        if st.startswith('#'):
            continue
        if st.startswith(';'):
            continue
        clean = TAG_RE.sub('', st).strip()
        if DEBUG_LINE.match(clean):
            continue
        ln = ln.replace('\xa0', ' ')
        lines.append(ln)
    body = '\n'.join(lines)
    boxes = []
    for pg in body.split('[p]'):
        segs = [strip_tags(x).strip() for x in pg.split('[r]')]
        segs = [s.replace('\u3000Unity', '').replace(' Unity', '').strip() for s in segs]
        segs = [s for s in segs if s]
        if segs:
            boxes.append(segs)
    return boxes

def emit_boxes(boxes, out, seen):
    for segs in boxes:
        merged = ''.join(segs)
        if not merged:
            continue
        if len(segs) >= 2:
            for s in segs:
                if s not in seen:
                    seen.add(s)
                    out.append(s)
            if merged not in seen:
                seen.add(merged)
                out.append(merged)
        else:
            s = segs[0]
            if s not in seen:
                seen.add(s)
                out.append(s)

def iter_blocks(t):
    """Yield (session_str, after_str) for each tb block, in order."""
    i = 0
    n = len(t)
    while i < n:
        m = TB_RE.search(t, i)
        if not m:
            break
        start = m.end()
        end = t.find(TB_END, start)
        if end < 0:
            break
        session = t[start:end]
        after = t[end + len(TB_END):]
        nxt = TB_RE.search(t, end + len(TB_END))
        between = after[:nxt.start() - (end + len(TB_END))] if nxt else after
        i = nxt.start() if nxt else n
        yield (session, between)

def extract(scenario_dir):
    out = []
    seen = set()
    speakers = {}
    files = sorted(glob.glob(os.path.join(scenario_dir, '*.ks')))
    for fn in files:
        b = open(fn, 'rb').read()
        if b[:3] == b'\xef\xbb\xbf':
            t = b.decode('utf-8-sig')
        else:
            try:
                t = b.decode('utf-8')
            except UnicodeDecodeError:
                t = b.decode('cp932', 'replace')
        for session, between in iter_blocks(t):
            for ln in session.split('\n'):
                st = ln.strip()
                if st.startswith('#') and len(st) > 1:
                    nm = st[1:].strip()
                    if nm:
                        speakers[nm] = speakers.get(nm, 0) + 1
                    break
            boxes = pages_of_session(session)
            emit_boxes(boxes, out, seen)
            for region in (session, between):
                for gm in GLINK_RE.finditer(region):
                    tm = re.search('text="([^"]*)"', gm.group(0))
                    if tm:
                        txt = tm.group(1).strip()
                        if txt and txt not in seen:
                            seen.add(txt)
                            out.append(txt)
    return (out, speakers)
if __name__ == '__main__':
    scenario_dir = sys.argv[1] if len(sys.argv) > 1 else 'ks/data/scenario'
    dst = sys.argv[2] if len(sys.argv) > 2 else None
    lines, speakers = extract(scenario_dir)
    if dst:
        with open(dst, 'wb') as f:
            f.write(b'\xef\xbb\xbf' + '\n'.join(lines).encode('utf-8') + b'\n')
        print('wrote', len(lines), 'lines ->', dst)
    else:
        for ln in lines:
            print(ln)
    print('--- top speakers ---')
    for nm, c in sorted(speakers.items(), key=lambda x: -x[1])[:12]:
        print('  %s : %d' % (nm, c))
