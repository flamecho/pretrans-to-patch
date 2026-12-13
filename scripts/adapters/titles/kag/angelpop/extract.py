#!/usr/bin/env python3
"""Angel ★ Pop / PC / kag
已解包 .ks 脚本目录；本作 KAG3 路径/跳转规则
历史阅读视图；详见README，非原生写回输入。"""
from pathlib import Path as _ResourcePath
import sys, os, re, glob
NAME_MAP = {'sf.琥珀': '琥珀', 'sf.ルキエル': 'ルキエル'}
OPTION_SEP = '\n'
SKIP_RANGES = {'sinario1.ks': [('input_name', 'start10')]}
_cls = {}

def tag_scan(s):
    """把 s 切成 ('t', 文本) / ('g', 标签名, 原始标签串) —— 属性里带 ] 的也能正确闭合"""
    out = []
    i = 0
    n = len(s)
    buf = []
    while i < n:
        c = s[i]
        if c != '[':
            buf.append(c)
            i += 1
            continue
        j = i + 1
        q = None
        while j < n:
            ch = s[j]
            if q:
                if ch == q:
                    q = None
            elif ch in '"\'':
                q = ch
            elif ch == ']':
                break
            j += 1
        if j >= n:
            buf.append(c)
            i += 1
            continue
        inner = s[i + 1:j]
        m = re.match('([A-Za-z_][A-Za-z0-9_]*)', inner)
        if not m:
            buf.append(c)
            i += 1
            continue
        if buf:
            out.append(('t', ''.join(buf)))
            buf = []
        out.append(('g', m.group(1), inner))
        i = j + 1
    if buf:
        out.append(('t', ''.join(buf)))
    return out

def parse_file(path):
    """返回 ([line, ...], [option, ...], stats)"""
    raw = _ResourcePath(path).read_bytes()
    txt = raw.decode('cp932')
    phys = txt.split('\r\n')
    lines = []
    options = []
    cur = []
    opt = None
    in_macro = 0
    in_script = 0
    carry = ''
    dead = False
    label = None
    skipping = False
    st = {'flush': 0, 'dead_drop': 0, 'skip_drop': 0, 'b_clear': 0, 'empty': 0, 'tail': 0, 'by': {}}
    ranges = SKIP_RANGES.get(os.path.basename(path), [])
    vmap = {}
    for m in re.finditer("f\\.(選択肢\\d+)='([^']*)'", txt):
        vmap['f.' + m.group(1)] = m.group(2)

    def flush(kind='click'):
        s = ''.join(cur).strip()
        del cur[:]
        if s:
            lines.append(s)
            st['flush'] += 1
            st['by'][kind] = st['by'].get(kind, 0) + 1
            if kind != 'click':
                st['b_clear'] += 1
        else:
            st['empty'] += 1
    for ln in phys:
        if ln.endswith('\\'):
            ln = ln[:-1]
        s = carry + ln
        carry = ''
        s = s.strip()
        if not s:
            continue
        if s.startswith(';'):
            continue
        if s.startswith('*'):
            nm = s[1:].split('|')[0].strip()
            label = nm
            dead = False
            if skipping and ranges and any((nm == e for _, e in ranges if True)):
                for b, e in ranges:
                    if nm == e and skipping == b:
                        skipping = False
            if ranges and (not skipping):
                for b, e in ranges:
                    if nm == b:
                        skipping = b
                        break
            if skipping:
                del cur[:]
                continue
            continue
        if s.startswith('@'):
            if re.match('@iscript\\b', s):
                in_script += 1
            elif re.match('@endscript\\b', s):
                in_script = max(0, in_script - 1)
            continue
        if in_script:
            if '[endscript' in s:
                in_script = max(0, in_script - 1)
            continue
        if skipping:
            st['skip_drop'] += 1
            continue
        toks = tag_scan(s)
        for tok in toks:
            if tok[0] == 't':
                t = tok[1]
                if dead:
                    if t.strip():
                        st['dead_drop'] += 1
                    continue
                (opt if opt is not None else cur).append(t)
                continue
            name = tok[1]
            if name == 'iscript':
                in_script += 1
                continue
            if name == 'endscript':
                in_script = max(0, in_script - 1)
                continue
            if in_script:
                continue
            if name == 'macro':
                in_macro += 1
                continue
            if name == 'endmacro':
                in_macro = max(0, in_macro - 1)
                continue
            if in_macro:
                continue
            if name in ('l', 'p'):
                flush(name)
            elif name in ('ct', 'cm', 'er'):
                flush('clear')
            elif name == 'r':
                pass
            elif name == 's':
                flush('s')
                dead = True
            elif name == 'link':
                flush('opt')
                opt = []
            elif name == 'endlink':
                if opt is not None:
                    o = ''.join(opt).strip()
                    if o:
                        options.append(o)
                    opt = None
            elif name == 'emb':
                m = re.search('exp\\s*=\\s*"?([^"\\]]+)"?', tok[2])
                k = m.group(1).strip() if m else ''
                if k in NAME_MAP:
                    t = NAME_MAP[k]
                    (opt if opt is not None else cur).append(t)
                elif k in vmap:
                    (opt if opt is not None else cur).append(vmap[k])
    n0 = len(lines)
    flush('tail')
    st['tail'] = 1 if len(lines) > n0 else 0
    return (lines, options, st)

def legacy_main():
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        return 1
    cmd, ksdir = (a[0], a[1])
    files = sorted(glob.glob(os.path.join(ksdir, '*.ks')))
    if cmd == 'stats':
        tot = 0
        for f in files:
            L, O, st = parse_file(f)
            tot += len(L)
            print('%-26s lines=%5d opts=%3d dead=%d skip=%d noclr=%d empty=%3d tail=%d bytes=%7d' % (os.path.basename(f), len(L), len(O), st['dead_drop'], st['skip_drop'], st['b_clear'], st['empty'], st['tail'], os.path.getsize(f)))
        print('--- total lines', tot)
        return 0
    if cmd == 'out':
        outfile = a[2]
        order = None
        if '--order' in a:
            order = a[a.index('--order') + 1].split(',')
        allines = []
        idx = {os.path.basename(f): f for f in files}
        seq = [idx[o] for o in order if o in idx] if order else files
        for f in seq:
            L, O, st = parse_file(f)
            allines.extend(L)
            allines.extend(O)
        body = '\n'.join(allines) + '\n'
        open(outfile, 'xb').write(b'\xef\xbb\xbf' + body.encode('utf-8'))
        print('wrote', outfile, len(allines), 'lines', len(body), 'chars')
        return 0
    print('unknown cmd')
    return 1

def public_main():
    """Explicit-input, exclusive-output entrypoint; never runs at import time."""
    import argparse as _argparse
    import sys as _sys
    from pathlib import Path as _Path
    parser = _argparse.ArgumentParser(description='Angel ★ Pop' + '：同游戏历史阅读视图适配器')
    parser.add_argument('--source', required=True, type=_Path, help='已解包 .ks 脚本目录；本作 KAG3 路径/跳转规则')
    parser.add_argument('--output', required=True, type=_Path, help='新的 UTF-8 阅读文本；拒绝覆盖和写入源目录')
    args = parser.parse_args()
    source = args.source.resolve(strict=True)
    output = args.output.resolve()
    if output.exists():
        parser.error('输出已存在，请选择新文件')
    if output == source or (source.is_dir() and output.is_relative_to(source)):
        parser.error('输出不能覆盖输入，也不能放在源目录内')
    print('READING VIEW: historical title profile; nonempty output is not proof of full coverage.', file=_sys.stderr)
    output.parent.mkdir(parents=True, exist_ok=True)
    old_argv = _sys.argv
    _sys.argv = [__file__] + ['out', str(source), str(output)]
    try:
        legacy_main()
    finally:
        _sys.argv = old_argv
    if not output.is_file() or not output.stat().st_size:
        raise ValueError('没有产生非空阅读文本；请核对版本和输入层级')
    text = output.read_text(encoding='utf-8-sig')
    if not text.strip():
        raise ValueError('阅读文本为空；不能据此声称已覆盖')
    return 0
if __name__ == '__main__':
    raise SystemExit(public_main())
