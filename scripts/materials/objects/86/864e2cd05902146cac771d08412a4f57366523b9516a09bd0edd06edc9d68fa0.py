"""Slow Damage final text extraction: resolve call args by register dataflow, dump raw events."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import io, os, sys, json, glob
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import sqparse
SCRIPT_ROOT = 'dec_script/media/script'
NUT = os.path.join(SCRIPT_ROOT, 'nut')
NUTS = os.path.join(SCRIPT_ROOT, 'nut', 'search')
SEARCHTEXT = os.path.join(SCRIPT_ROOT, 'function', 'function_searchtext.nut')
CARRIERS = {'Print': 1, 'OpeningTextIn': 1, 'CreateTutorialText': 0, 'SetChoice': None, 'MakeRefer': 0, 'MakeNegativeOn': 0, 'MakePositiveOn': 0, 'MakePaletteOn': 1}

def walk_funcs(f, path, out):
    name = f.name[1] if f.name and f.name[0] == 'str' else ''
    p = path + '/' + name if path else name
    out.append((p, f))
    for i, s in enumerate(f.funcs):
        walk_funcs(s, p + '#' + str(i), out)

def lit_str(x, idx):
    if 0 <= idx < len(x.literals) and x.literals[idx][0] == 'str':
        return x.literals[idx][1]
    return None

def resolve_args(x, prep_idx, name, count_before=300):
    """Return list of (value) for each arg of the call starting at prep_idx."""
    ins = x.instr
    this = ins[prep_idx][4]
    regs = {}
    start = max(0, prep_idx - count_before)
    for k in range(start, prep_idx):
        apply_instr(x, ins[k], regs)
    j = prep_idx + 1
    n = len(ins)
    while j < n:
        op, a1, a0, a2, a3 = ins[j]
        if op == 6 and a2 == this and (a1 == ins[prep_idx][2]):
            nargs = a3 - 1
            args = [regs.get(this + 1 + k) for k in range(max(0, nargs))]
            return (j, args)
        apply_instr(x, ins[j], regs)
        j += 1
    return (None, [])

def apply_instr(x, t, regs):
    op, a1, a0, a2, a3 = t
    if op == 1:
        regs[a0] = x.literals[a1] if 0 <= a1 < len(x.literals) else None
    elif op == 2:
        regs[a0] = ('int', a1)
    elif op == 3:
        regs[a0] = ('float', None)
    elif op == 4:
        regs[a0] = x.literals[a1] if 0 <= a1 < len(x.literals) else None
        regs[a2] = x.literals[a3] if 0 <= a3 < len(x.literals) else None
    elif op == 10:
        regs[a0] = regs.get(a1)
    elif op == 9:
        regs[a0] = None
    elif op in (11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 25, 26, 27, 29, 30, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 51, 52, 53, 54, 58, 59, 60, 61):
        if a0 < 250:
            regs[a0] = None
    elif op == 24:
        for k in range(a1):
            regs[a0 + k] = ('null', None)
    if op == 6 and a0 < 250:
        regs[a0] = None
    if op == 8:
        regs[a0] = None

def collect_file(fn, order_key):
    f, meta = sqparse.load(fn)
    fl = []
    walk_funcs(f, '', fl)
    evs = []
    for path, x in fl:
        ins = x.instr
        for i, t in enumerate(ins):
            op, a1, a0, a2, a3 = t
            if op != 8:
                continue
            nm = lit_str(x, a1)
            if nm not in CARRIERS:
                continue
            callidx, args = resolve_args(x, i, nm)
            if callidx is None:
                evs.append({'file': fn, 'func': path, 'idx': i, 'cmd': nm, 'err': 'no matching CALL', 'args': []})
                continue
            spec = CARRIERS[nm]
            vals = []
            if spec is None:
                for k, v in enumerate(args):
                    if k == 0:
                        continue
                    vals.append(v[1] if v and v[0] == 'str' else None)
            else:
                v = args[spec] if spec < len(args) else None
                vals.append(v[1] if v and v[0] == 'str' else None)
            evs.append({'file': fn, 'func': path, 'idx': i, 'callidx': callidx, 'cmd': nm, 'nargs': len(args), 'args': vals})
    return evs

def main():
    files = []
    for fn in sorted(glob.glob(os.path.join(NUT, '*.nut'))):
        files.append((0, os.path.basename(fn), fn))
    for fn in sorted(glob.glob(os.path.join(NUTS, '*.nut'))):
        files.append((1, os.path.basename(fn), fn))
    files.append((2, os.path.basename(SEARCHTEXT), SEARCHTEXT))
    files.sort(key=lambda z: (z[0], z[1]))
    out = []
    for ordk, base, fn in files:
        try:
            evs = collect_file(fn, ordk)
        except Exception as e:
            print('FAIL', fn, e)
            continue
        for e in evs:
            e['ord'] = ordk
            e['base'] = base
        out.extend(evs)
    with open('events_final.jsonl', 'w', encoding='utf-8') as fo:
        for e in out:
            fo.write(json.dumps(e, ensure_ascii=False) + '\n')
    import collections
    c = collections.Counter((e['cmd'] for e in out))
    print('files', len(files), 'events', len(out))
    print(dict(c))
    errs = [e for e in out if 'err' in e]
    print('errors', len(errs))
    for e in errs[:5]:
        print(e)
    miss = [e for e in out if 'err' not in e and all((v is None for v in e['args']))]
    print('all-None args', len(miss))
    for e in miss[:5]:
        print(e)
if __name__ == '__main__':
    main()
