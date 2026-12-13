# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
import zlib, re, sys, os
KANA = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff]')
MENU_RE = re.compile('^MENU (\\d+) (.*)$')
NAMEPLATE = re.compile('^[\\u3040-\\u30ff\\u4e00-\\u9fff]+（\\d+[-－]?\\d*）\\s*$')
INLINE_NAME = re.compile('^[\\u3040-\\u30ff\\u4e00-\\u9fff]+＠＃（[^）]*）\\s*$')

def read_chunks(path):
    b = open(path, 'rb').read()
    out = []
    i, n = (0, len(b))
    while i < n - 1:
        if b[i] == 120 and b[i + 1] in (1, 156, 218):
            try:
                do = zlib.decompressobj()
                o = do.decompress(b[i:])
                if len(o) > 20:
                    out.append(o)
                rem = do.unused_data
                if not rem:
                    break
                i = n - len(rem)
                continue
            except Exception:
                pass
        i += 1
    return out

def is_text(l):
    if not l:
        return False
    if l.startswith('$'):
        return False
    if ord(l[0]) < 128:
        return bool(KANA.search(l))
    return True

def extract(scenario_path):
    chunks = read_chunks(scenario_path)
    out = []
    seen = set()
    run = []

    def flush():
        if not run:
            return
        segs = [''.join(s) for s in run if s]
        run.clear()
        if not segs:
            return
        merged = ''.join(segs)
        if not merged or merged in seen:
            return
        seen.add(merged)
        if len(segs) >= 2:
            for s in segs:
                out.append(s)
            out.append(merged)
        else:
            out.append(merged)
    for o in chunks:
        for raw in o.split(b'\n'):
            l = raw.decode('cp932', 'replace').replace('\x00', '').rstrip('\r').strip('\n')
            if l == '':
                if run and run[-1]:
                    run.append([])
                continue
            if l == 'MENU_CHOICE' or l == 'MENU':
                flush()
                continue
            m = MENU_RE.match(l)
            if m:
                flush()
                text = m.group(2)
                if text and text not in seen:
                    seen.add(text)
                    out.append(text)
                continue
            if l.startswith('●'):
                flush()
                text = l[1:].strip()
                if text and text not in seen:
                    seen.add(text)
                    out.append(text)
                continue
            if l.startswith('→') or re.fullmatch('→［[^］]*］', l):
                flush()
                continue
            if l.strip() in ('ＢE',):
                flush()
                continue
            if l.startswith('（※'):
                flush()
                continue
            if INLINE_NAME.fullmatch(l):
                flush()
                continue
            if l.startswith('$') or NAMEPLATE.fullmatch(l) or (ord(l[0]) < 128 and (not KANA.search(l))):
                flush()
                continue
            if not run or not run[-1]:
                run.append([l])
            else:
                run[-1].append(l)
    flush()
    return out
if __name__ == '__main__':
    here = os.path.dirname(os.path.abspath(__file__))
    if len(sys.argv) > 1:
        sc = sys.argv[1]
    else:
        sc = os.path.join(here, 'extracted', '[JP]PLEASURE☆', 'scenario.arc')
    lines = extract(sc)
    if len(sys.argv) > 2:
        dst = sys.argv[2]
        with open(dst, 'wb') as f:
            f.write(b'\xef\xbb\xbf')
            for ln in lines:
                f.write(ln.encode('utf-8'))
                f.write(b'\n')
        print('wrote', len(lines), 'lines ->', dst)
    else:
        for ln in lines:
            print(ln)
