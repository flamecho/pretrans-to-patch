"""Build final text: pages from TypeBegin+Print (click segments), plus one-line carriers."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import io, os, sys, json, glob, re, collections
import sqparse
from extract_final import walk_funcs, lit_str, resolve_args, CARRIERS, NUT, NUTS, SEARCHTEXT
TAG = re.compile('<[^<>]*>')
RUBY = re.compile('#\\{([^}]*)\\}([^#]*)#')
SKIP = {'SetChoice'}
CARRIERS = dict(CARRIERS)
CARRIERS['MakePaletteOn'] = 0

def clean_seg(seg):
    out = []
    for ln in re.split('\\r\\n|\\r|\\n', seg):
        ln = RUBY.sub(lambda m: m.group(2), ln)
        ln = TAG.sub('', ln)
        if ln.lstrip().startswith('//'):
            continue
        ln = ln.replace('\u3000', '').replace(' ', '').replace('\t', '')
        if ln:
            out.append(ln)
    return ''.join(out)
CLICKTAG = re.compile('<K>|<\\?>')

def split_clicks(text):
    lines = []
    for ln in re.split('\\r\\n|\\r|\\n', text):
        if ln.lstrip().startswith('//'):
            continue
        lines.append(ln)
    t = '\n'.join(lines)
    segs = []
    for part in CLICKTAG.split(t):
        for para in re.split('\\n\\n+', part):
            s = clean_seg(para)
            if s:
                segs.append(s)
    return segs

def collect(fn):
    f, meta = sqparse.load(fn)
    fl = []
    walk_funcs(f, '', fl)
    res = []
    for path, x in fl:
        evs = []
        for i, t in enumerate(x.instr):
            if t[0] != 8:
                continue
            nm = lit_str(x, t[1])
            if nm != 'TypeBegin' and nm not in CARRIERS and (nm not in SKIP):
                continue
            callidx, args = resolve_args(x, i, nm)
            if callidx is None:
                continue
            rec = {'func': path, 'idx': i, 'cmd': nm}
            if nm in CARRIERS:
                spec = CARRIERS[nm]
                if spec is None:
                    vals = [v[1] if v and v[0] == 'str' else None for v in args[1:]]
                else:
                    v = args[spec] if spec < len(args) else None
                    vals = [v[1] if v and v[0] == 'str' else None]
                rec['args'] = vals
            evs.append(rec)
        evs.sort(key=lambda z: z['idx'])
        res.append((path, evs))
    return res

def main():
    files = []
    for fn in sorted(glob.glob(os.path.join(NUT, '*.nut'))):
        files.append((0, os.path.basename(fn), fn))
    for fn in sorted(glob.glob(os.path.join(NUTS, '*.nut'))):
        files.append((1, os.path.basename(fn), fn))
    files.append((2, os.path.basename(SEARCHTEXT), SEARCHTEXT))
    files.sort(key=lambda z: (z[0], z[1]))
    lines = []
    metas = []
    stats = collections.Counter()
    click_dist = collections.Counter()
    multi_pages = []
    for ordk, base, fn in files:
        for func, evs in collect(fn):
            cur = None
            items = []

            def close():
                nonlocal cur
                if cur is not None:
                    items.append(cur)
                    cur = None
            for e in evs:
                cmd = e['cmd']
                if cmd == 'TypeBegin':
                    close()
                    cur = {'kind': 'page', 'prints': [], 'idx': e['idx'], 'func': func, 'file': base}
                    continue
                if cmd == 'Print':
                    if cur is None:
                        cur = {'kind': 'page', 'prints': [], 'idx': e['idx'], 'func': func, 'file': base}
                    cur['prints'].append(e['args'][0] if e['args'] else None)
                    continue
                if cmd in SKIP:
                    continue
                close()
                val = e['args'][0] if e['args'] else None
                if val:
                    items.append({'kind': 'line', 'cmd': cmd, 'text': val, 'idx': e['idx']})
            close()
            pal_run = set()
            for it in items:
                if it['kind'] == 'line':
                    s = clean_seg(it['text'])
                    if not s:
                        continue
                    if it['cmd'] == 'MakePaletteOn':
                        if s in pal_run:
                            stats['palette_dedup'] += 1
                            continue
                        pal_run.add(s)
                    else:
                        pal_run = set()
                    lines.append(s)
                    metas.append({'file': base, 'func': func, 'idx': it.get('idx'), 'kind': 'line', 'cmd': it['cmd']})
                    stats['carrier_' + it['cmd']] += 1
                    continue
                pal_run = set()
                segs = []
                for t in it['prints']:
                    if t:
                        segs.extend(split_clicks(t))
                segs = [s for s in segs if s]
                if not segs:
                    stats['empty_pages'] += 1
                    continue
                stats['pages'] += 1
                click_dist[len(segs)] += 1
                base_meta = {'file': it['file'], 'func': it['func'], 'idx': it['idx'], 'kind': 'page', 'prints': it['prints']}
                if len(segs) > 1:
                    multi_pages.append((it['file'], it['func'], it['idx'], len(segs)))
                    for k, sg in enumerate(segs):
                        lines.append(sg)
                        metas.append(dict(base_meta, seg=k, nseg=len(segs), merged=False))
                    lines.append(''.join(segs))
                    metas.append(dict(base_meta, seg=None, nseg=len(segs), merged=True))
                else:
                    lines.append(segs[0])
                    metas.append(dict(base_meta, seg=0, nseg=1, merged=False))
    with open('built_lines.txt', 'w', encoding='utf-8', newline='\n') as fo:
        fo.write('\n'.join(lines) + '\n')
    with open('built_meta.jsonl', 'w', encoding='utf-8', newline='\n') as fo:
        for i, (ln, m) in enumerate(zip(lines, metas), 1):
            m['line'] = i
            m['len'] = len(ln)
            fo.write(json.dumps(m, ensure_ascii=False) + '\n')
    with open('built_stats.json', 'w', encoding='utf-8') as fo:
        json.dump({'stats': dict(stats), 'click_dist': dict(click_dist), 'multi_pages': multi_pages, 'lines': len(lines)}, fo, ensure_ascii=False)
    print('lines', len(lines))
    print(dict(stats))
    print('click_dist', dict(click_dist))
    print('multi_pages', multi_pages)
if __name__ == '__main__':
    main()
