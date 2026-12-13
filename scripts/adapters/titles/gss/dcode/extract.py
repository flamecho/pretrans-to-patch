#!/usr/bin/env python3
"""DistortedCode ―生者の残り香― / NS / TAKUYO GSS SCR 3.00
历史点击/整页双版阅读提取，非写回记录。"""
from pathlib import Path as _ResourcePath
import struct
SIZES = {0: 1, 1: 4, 2: 2, 3: None, 4: 2, 5: 4, 6: 2, 7: 2, 8: 2}

def disasm(b, start=16):
    if len(b) < 16 or not b.startswith(b'SCR 3.00'):
        raise ValueError('not supported SCR 3.00')
    i, n = (start, len(b))
    out = []
    while i + 6 <= n:
        op = struct.unpack_from('<H', b, i)[0]
        size = struct.unpack_from('<H', b, i + 2)[0]
        if size < 6 or i + size > n:
            return (out, (i, 'sizebad', size))
        ident = struct.unpack_from('<H', b, i + 4)[0]
        p = i + 6
        ops = []
        ok = True
        while p < i + size:
            t = b[p]
            p += 1
            if t == 3:
                e = b.find(b'\x00', p, i + size + 1)
                if e < 0 or e > i + size:
                    return (out, (i, 'str', t))
                ops.append((3, b[p:e].decode('cp932', 'strict')))
                p = e + 1
            else:
                sz = SIZES.get(t)
                if sz is None:
                    return (out, (i, 'type%#x' % t, t))
                if p + sz > i + size:
                    return (out, (i, 'ovf', t))
                ops.append((t, b[p:p + sz].hex()))
                p += sz
        if p != i + size:
            return (out, (i, 'misalign', (p - i, size)))
        out.append((i, op, size, ident, ops))
        i += size
    if i != n:
        return (out, (i, 'trailing-bytes', n - i))
    return (out, None)
import os
import re
import sys
import collections
ROM = ''
OUT = ''
SLOT = {'0c02': '澪'}
SYSTEM = {'AUTOEXEC', 'INIT', 'PRG_ROUTE', 'PRG_BG', 'PRG_EFFECT', 'PRG_EFFECTSTOP', 'PRG_NAME', 'PRG_PLATE', 'PRG_STAND', 'PRG_TEXT', 'RELOAD', 'SELECT', 'SELECT2', 'YURASHI', 'NAZOTOKI', 'PSY007X'}
MSG = {90, 252}
TITLE = 240
OPT = 92
RE_RUBY = re.compile('#r([^|#]*)\\|([^#]*)#')
CHAP = {'PSY': 0, 'KAS': 1, 'OCC': 2, 'TRU': 3}

def decode_ruby(s):
    return RE_RUBY.sub(lambda m: m.group(1), s)

def subst(s, ops):
    if '%s' not in s:
        return (s, False)
    values = [SLOT.get(v) for t, v in ops if t == 6]
    if s.count('%s') != len(values) or any((v is None for v in values)):
        raise ValueError('unsupported dynamic-name slot/arity; do not silently drop it')
    it = iter(values)
    return (re.sub('%s', lambda match: next(it), s), True)

def fragments(raw, ops):
    """split one instruction string into click fragments.
    returns list of (text, cont) where cont=True -> next fragment is on the same display line"""
    out = []
    cur = []
    conn = False
    i = 0
    n = len(raw)
    while i < n:
        c = raw[i]
        if c == '\\' and i + 1 < n:
            k = raw[i + 1]
            if k == 'd':
                out.append((''.join(cur), conn))
                cur = []
                conn = False
                i += 2
                continue
            if k == 'u':
                conn = True
                i += 2
                continue
            if k == 'n':
                i += 2
                continue
            cur.append(k if k != 'u' else '')
            i += 2
            continue
        cur.append(c)
        i += 1
    if cur:
        out.append((''.join(cur), False))
    return out

def clean(s):
    s = decode_ruby(s)
    s = re.sub('@[a-zA-Z]', '', s)
    s = re.sub('[\\x00-\\x08\\x0b-\\x1f]', '', s)
    return s.strip().strip('\u3000').strip()

def emit_page(page, lines, stats):
    """一页（一个文本框）＝ 若干显示行，整页同时上屏。
    双版对照：先列各行，再列合并行（A,B,C,ABC）；单行页不重复。
    ★互斥对（0xfc 的 %s 版 / 0x5a 的实名版）必须在**段级**先去重，
      否则两版都会被拼进合并行，出现同句重复。"""
    if not page:
        return
    ded = []
    for t, hv in page:
        if ded and ded[-1][0] == t and (ded[-1][1] != hv):
            stats['drop_dup'] += 1
            continue
        ded.append((t, hv))
    page = ded
    if len(page) > 1:
        for t, hv in page:
            lines.append(('msg', t, hv))
        lines.append(('msg', ''.join((t for t, _ in page)), any((h for _, h in page))))
        stats['dual_page'] += 1
    else:
        lines.append(('msg', page[0][0], page[0][1]))

def build():
    ents, _ = read_index(os.path.join(ROM, 'SCRDATA.BIN'))
    arc = _ResourcePath(os.path.join(ROM, 'SCRDATA.ARC')).read_bytes()
    scripts = {}
    for e in ents:
        if e['isp'] != 0 or e['usz'] != e['sz']:
            raise ValueError('packed LSDARC member unsupported')
        if e['off'] + e['sz'] > len(arc):
            raise ValueError('LSDARC member outside arc')
        blob = arc[e['off']:e['off'] + e['sz']]
        if not blob.startswith(b'SCR 3.00'):
            raise ValueError('not SCR 3.00: ' + e['name'])
        name = e['name'].upper()
        if name in scripts:
            raise ValueError('duplicate script name')
        scripts[name] = blob
    route, err = disasm(scripts['PRG_ROUTE'])
    if not not err:
        raise ValueError(err)
    route_order = []
    for off, op, size, ident, o in route:
        if op == 30:
            ss = [v for t, v in o if t == 3]
            if len(ss) >= 2 and ss[0].lower().endswith('.scr'):
                nm = ss[0][:-4].upper()
                if nm not in route_order:
                    route_order.append(nm)
    idx = {nm: i for i, nm in enumerate(route_order)}

    def key(nm):
        m = re.match('([A-Z]{3})(\\d+)', nm)
        if not m:
            return (9, 0, 0)
        return (CHAP.get(m.group(1), 5), int(m.group(2)), idx.get(nm, 999))
    todo = [nm for nm in scripts if nm not in SYSTEM and nm in idx]
    todo.sort(key=key)
    lines = []
    stats = collections.Counter()
    for nm in todo:
        res, err = disasm(scripts[nm])
        if not not err:
            raise ValueError((nm, err))
        buf = []
        page = []
        for off, op, size, ident, o in res:
            ss = [v for t, v in o if t == 3]
            if op in MSG and ss:
                stats['op_%#x' % op] += 1
                txt, hasvar = subst(ss[0], o)
                if hasvar:
                    stats['var'] += 1
                stats['ruby'] += len(RE_RUBY.findall(txt))
                frs = fragments(txt, o)
                stats['frag'] += len(frs)
                if len(frs) > 1:
                    stats['multi_frag_op'] += 1
                for txt2, conn in frs:
                    t = clean(txt2)
                    if t:
                        buf.append((t, hasvar))
                    else:
                        stats['empty_frag'] += 1
                    if not conn:
                        if buf:
                            join = ''.join((x[0] for x in buf))
                            stats['merge'] += len(buf) - 1
                            page.append((join, any((x[1] for x in buf))))
                            buf = []
                            if not txt.rstrip().endswith(('\\d', '\\u')):
                                emit_page(page, lines, stats)
                                page = []
            elif op == TITLE and ss:
                t = clean(ss[0])
                if t:
                    stats['title'] += 1
                    lines.append(('title', t, False))
            elif op == OPT:
                for s in ss:
                    body = s.rsplit(',', 1)[0]
                    t = clean(body)
                    if t:
                        stats['opt'] += 1
                        lines.append(('opt', t, False))
        if buf:
            stats['merge'] += len(buf) - 1
            page.append((''.join((x[0] for x in buf)), any((x[1] for x in buf))))
            buf = []
        emit_page(page, lines, stats)
    dedup = []
    for it in lines:
        if dedup and it[0] == 'msg' and (dedup[-1][0] == 'msg') and (it[1] == dedup[-1][1]) and (it[2] != dedup[-1][2]):
            stats['drop_dup'] += 1
            continue
        dedup.append(it)
    lines = dedup
    return (lines, stats)

def legacy_main():
    lines, stats = build()
    with open(OUT, 'x', encoding='utf-8-sig', newline='\n') as f:
        for _, t, _ in lines:
            f.write(t + '\n')
    body = sum((1 for x in lines if x[0] == 'msg'))
    print('total %d  msg %d  title %d  opt %d  drop_dup %d' % (len(lines), body, stats['title'], stats['opt'], stats['drop_dup']))
    print('stats', dict(stats))
    print('closure: ops %d = frag %d = lines(%d) + merge(%d) + empty(%d)' % (stats['op_0x5a'] + stats['op_0xfc'], stats['frag'], len(lines) - stats['title'] - stats['opt'], stats['merge'], stats['empty_frag']))
    L2 = [len(t) for _, t, _ in lines]
    L2.sort()
    print('len max %d p95 %d median %d' % (L2[-1], L2[int(len(L2) * 0.95)], L2[len(L2) // 2]))
    print('bytes', os.path.getsize(OUT))

def read_index(path):
    data = _ResourcePath(path).read_bytes()
    if len(data) < 16 or data[:12] != b'LSDARC V.100':
        raise ValueError('not LSDARC V.100')
    count = struct.unpack_from('<I', data, 12)[0]
    if count > (len(data) - 16) // 17:
        raise ValueError('impossible index count')
    pos = 16
    entries = []
    for i in range(count):
        if pos + 16 > len(data):
            raise ValueError('truncated LSDARC index record')
        isp, off, usz, sz = struct.unpack_from('<IIII', data, pos)
        pos += 16
        end = data.find(b'\x00', pos)
        if end < 0:
            raise ValueError('unterminated LSDARC filename')
        name = data[pos:end].decode('cp932')
        pos = end + 1
        if not name:
            raise ValueError('empty LSDARC filename')
        entries.append(dict(idx=i, isp=isp, off=off, usz=usz, sz=sz, name=name))
    if pos != len(data):
        raise ValueError('unconsumed LSDARC index tail')
    ranges = sorted(((e['off'], e['off'] + e['sz']) for e in entries if e['sz']))
    for before, after in zip(ranges, ranges[1:]):
        if before[1] > after[0]:
            raise ValueError('overlapping LSDARC members')
    return (entries, pos)

def public_main():
    """Explicit-input, exclusive-output entrypoint; never runs at import time."""
    import argparse as _argparse
    import sys as _sys
    from pathlib import Path as _Path
    parser = _argparse.ArgumentParser(description='DistortedCode ―生者の残り香―' + '：同游戏历史阅读视图适配器')
    parser.add_argument('--source', required=True, type=_Path, help='已解包 RomFS 根，包含 SCRDATA.BIN 与 SCRDATA.ARC')
    parser.add_argument('--output', required=True, type=_Path, help='新的 UTF-8 阅读文本；拒绝覆盖和写入源目录')
    args = parser.parse_args()
    source = args.source.resolve(strict=True)
    output = args.output.resolve()
    if output.exists():
        parser.error('输出已存在，请选择新文件')
    if output == source or (source.is_dir() and output.is_relative_to(source)):
        parser.error('输出不能覆盖输入，也不能放在源目录内')
    global ROM, OUT
    ROM, OUT = (str(source), str(output))
    print('READING VIEW: title-specific dual click/page export; nonempty output is not proof of all UI.', file=_sys.stderr)
    output.parent.mkdir(parents=True, exist_ok=True)
    old_argv = _sys.argv
    _sys.argv = [__file__] + [str(source), str(output)]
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
