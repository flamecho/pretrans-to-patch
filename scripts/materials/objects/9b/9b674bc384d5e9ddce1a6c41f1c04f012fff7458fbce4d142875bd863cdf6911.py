"""Build one-click-per-line text from extracted scenario members."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import glob, os, re, sys, unicodedata
RAW = _ptp_config.value('input_28c92e2b3b')
OUT = _ptp_config.value('input_b5ca30637f')

def w(s):
    return sum((2 if unicodedata.east_asian_width(c) in 'WF' else 1 for c in s))

def load():
    files = sorted(glob.glob(RAW + '/s*.txt'), key=lambda p: int(re.search('s(\\d+)', p).group(1)))
    return [(os.path.basename(f), open(f, 'rb').read().decode('cp932')) for f in files]

def parse(txt):
    """-> list of ('line'|'title'|'menu', text) in script order."""
    out = []
    page = []

    def flush():
        nonlocal page
        if page:
            if re.match('^【[^】]{1,20}】$', page[0]) and (not re.search('[。、…‥]', page[0])):
                page = page[1:]
        if page:
            s = ''.join(page)
            if s.strip('\u3000 \t'):
                out.append(('line', s))
            page = []
    for raw in txt.split('\r'):
        ln = raw.rstrip('\ufeff')
        if ln == '':
            flush()
            continue
        if ln.startswith('#'):
            continue
        if ln.startswith('/'):
            if ln.startswith('/TITLE'):
                flush()
                t = ln[6:].strip()
                t = t[1:-1] if t.startswith('【') and t.endswith('】') else t
                out.append(('title', t))
            elif ln.startswith('/MENU'):
                flush()
                out.append(('menu', ln[5:].strip()))
            else:
                flush()
            continue
        if ln.startswith('*'):
            flush()
            continue
        page.append(ln)
    flush()
    return out
N = 8

def dedupe(per_file):
    """Drop later verbatim re-runs (>=N consecutive lines) of already emitted text."""
    emitted = set()
    out, report = ([], [])
    for name, items in per_file:
        seq = [s if k == 'line' else '\x00' + k + '\x00' + s for k, s in items]
        keep = [True] * len(seq)
        i = 0
        while i + N <= len(seq):
            if tuple(seq[i:i + N]) in emitted:
                e = i + N
                while e < len(seq) and tuple(seq[e - N + 1:e + 1]) in emitted:
                    e += 1
                for t in range(i, e):
                    keep[t] = False
                report.append((name, i, e - i, items[i][1][:30]))
                i = e
            else:
                i += 1
        kept = [items[t] for t in range(len(items)) if keep[t]]
        for t in range(len(seq) - N + 1):
            if keep[t]:
                emitted.add(tuple(seq[t:t + N]))
        out.extend(((name, k, s) for k, s in kept))
    return (out, report)
PATCH = [('s075', '「そ……っ\u3000そんなんじゃねーって！', '「そ……っ\u3000そんなんじゃねーって！」'), ('s123', '「やっぱ生きてんのか？！', '「やっぱ生きてんのか？！」')]

def main():
    per_file = [(name, parse(txt)) for name, txt in load()]
    recs, report = dedupe(per_file)
    print('dedupe dropped', sum((r[2] for r in report)), 'lines in', len(report), 'runs')
    for r in report:
        print('  %-10s idx=%-3d n=%-3d %s' % r)
    fixed = []
    patched = []
    for name, kind, s in recs:
        for fn, old, new in PATCH:
            if s == old or s.startswith(old):
                s2 = new + s[len(old):]
                fixed.append((fn, s, s2))
                s = s2
                break
        patched.append((name, kind, s))
    for fn, old, new in fixed:
        print('PATCH %s\n  - %s\n  + %s' % (fn, old, new))
    recs = patched
    with open(OUT, 'w', encoding='utf-8-sig', newline='\n') as f:
        for name, kind, s in recs:
            f.write(s + '\n')
    print('lines', len(recs), 'kinds', {k: sum((1 for r in recs if r[1] == k)) for k in ('line', 'title', 'menu')})
    import collections
    c = collections.Counter((w(s) for n, k, s in recs if k == 'line'))
    print('width top', sorted(c.items())[-8:])
    d = collections.Counter((s for n, k, s in recs if k == 'line'))
    print('dup lines', sum((v - 1 for v in d.values() if v > 1)), d.most_common(3))
main()
