#!/usr/bin/env python3
"""BYAKKO ～四神部隊炎恋記～ / NS / stcm2l
SCRIPT/*.DAT 和 dbDictionary.gbin；本作双写指令变体
阅读视图；不会生成可写回记录。详见本目录 README。"""
from pathlib import Path as _ResourcePath
import argparse
import glob
import os
import re
import struct
JP = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff\\u3000-\\u303f\\uff01-\\uff60]')
KANA = re.compile('^[ぁ-んァ-ヴー・]+$')
RUBY = re.compile('#Ruby\\[([^,\\]]*),[^\\]]*\\]')
NAME1, NAME2 = ('佐野', 'ゆずりは')
DROP_OPS = {53, 54, 310}
NAME_OPS = {353, 354, 355, 356, 357}

def scan(d):
    """→ texts（正文/名札/扉文，带 op）/ 选项"""
    n = len(d)
    recs = []
    sure = set()
    for m in re.finditer(b'sure\\d+', d):
        q = m.start() - 8
        if q >= 0 and struct.unpack_from('<I', d, q)[0] == 1:
            sure.add(q)
    i = 0
    while i < n - 12:
        k, one, L = struct.unpack_from('<3I', d, i)
        if one == 1 and L % 4 == 0 and (4 <= L <= 32768) and (k == L // 4) and (i + 20 + L <= n):
            raw = d[i + 12:i + 12 + L].rstrip(b'\x00')
            if raw and all((b >= 32 for b in raw)) and (d[i - 8:i - 4] == b'\x10\x00\x00\x00'):
                try:
                    s = raw.decode('utf-8')
                except Exception:
                    s = None
                if s and JP.search(s) and all((ord(c) >= 32 for c in s)):
                    op = struct.unpack_from('<I', d, i - 20)[0]
                    tr = struct.unpack_from('<I', d, i + 16 + L)[0]
                    recs.append({'i': i, 'end': i + 12 + L, 'op': op, 'tr': tr, 's': s})
                    i += 12 + L
                    continue
        i += 4
    opts = []
    seen = set()
    for q in sorted(sure):
        for back in range(8, 520, 4):
            p = q - back
            if p < 8:
                break
            one, L = struct.unpack_from('<II', d, p)
            if one != 1 or L % 4 or (not 4 <= L <= 512):
                continue
            if p + 8 + L > q:
                continue
            gap = d[p + 8 + L:q]
            if len(gap) > 32 and any(gap):
                continue
            raw = d[p + 8:p + 8 + L].rstrip(b'\x00')
            try:
                t = raw.decode('utf-8')
            except Exception:
                continue
            if not (JP.search(t) and all((ord(c) >= 32 for c in t))):
                continue
            if p not in seen:
                seen.add(p)
                opts.append({'i': p, 's': t})
            break
    return (recs, opts)

def clean(s):
    s = RUBY.sub('\\1', s)
    s = s.replace('#Name[1]', NAME1).replace('#Name[2]', NAME2)
    s = s.replace('#n', '')
    return s.strip()

def build(path):
    d = _ResourcePath(path).read_bytes()
    recs, opts = scan(d)
    stream = [('t', r) for r in recs] + [('o', r) for r in opts]
    stream.sort(key=lambda x: x[1]['i'])
    lines = []
    box = []
    st = {'box': 0, 'name': 0, 'title': 0, 'sys': 0, 'opt': 0}

    def flush():
        nonlocal box
        if box:
            s = clean(''.join(box))
            if s:
                lines.append(s)
                st['box'] += 1
        box = []
    for kind, r in stream:
        if kind == 'o':
            flush()
            s = clean(r['s'])
            if s:
                lines.append(s)
                st['opt'] += 1
            continue
        op, tr = (r['op'], r['tr'])
        if op in NAME_OPS:
            st['name'] += 1
            continue
        if op == 307:
            box.append(r['s'])
            if tr == 500:
                flush()
        elif op == 351:
            flush()
            s = clean(r['s'])
            if s:
                lines.append(s)
                st['title'] += 1
        else:
            st['sys'] += 1
    flush()
    return (lines, st)

def dictionary(path):
    d = _ResourcePath(path).read_bytes()
    parts = [x for x in d.split(b'\x00')]
    strs = []
    for p in parts:
        if len(p) < 2:
            continue
        try:
            t = p.decode('utf-8')
        except Exception:
            continue
        if all((ord(c) >= 32 for c in t)):
            strs.append(t)
    out = []
    i = 0
    while i + 2 < len(strs) + 1:
        if i + 2 < len(strs) and KANA.match(strs[i + 1]) and (not KANA.match(strs[i])):
            head, body = (strs[i], strs[i + 2])
            out.append('【%s】%s' % (clean(head), clean(body)))
            i += 3
        else:
            i += 1
    return out

def legacy_main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--script', default='')
    ap.add_argument('--dict', default='')
    ap.add_argument('--out', required=True)
    ap.add_argument('--no-dict', action='store_true')
    a = ap.parse_args()
    files = [p for p in sorted(glob.glob(os.path.join(a.script, '*.DAT')), key=lambda p: int(os.path.splitext(os.path.basename(p))[0])) if int(os.path.splitext(os.path.basename(p))[0]) >= 100]
    lines = []
    tot = {'box': 0, 'name': 0, 'title': 0, 'sys': 0, 'opt': 0}
    for p in files:
        ls, st = build(p)
        lines.extend(ls)
        for k in tot:
            tot[k] += st.get(k, 0)
    dict_lines = [] if a.no_dict else dictionary(a.dict)
    print('files', len(files), 'lines', len(lines), 'dict', len(dict_lines), tot)
    body = '\n'.join(lines + dict_lines) + '\n'
    os.makedirs(os.path.dirname(a.out) or '.', exist_ok=True)
    open(a.out, 'xb').write(b'\xef\xbb\xbf' + body.encode('utf-8'))

def public_main():
    """Explicit-input, exclusive-output entrypoint; never runs at import time."""
    import argparse as _argparse
    import sys as _sys
    from pathlib import Path as _Path
    parser = _argparse.ArgumentParser(description='BYAKKO ～四神部隊炎恋記～' + '：同游戏历史阅读视图适配器')
    parser.add_argument('--source', required=True, type=_Path, help='SCRIPT/*.DAT 和 dbDictionary.gbin；本作双写指令变体')
    parser.add_argument('--output', required=True, type=_Path, help='新的 UTF-8 阅读文本；拒绝覆盖和写入源目录')
    parser.add_argument('--table', required=True, type=_Path, help='选择肢/字典/CORE/script.dat，具体见本目录说明')
    args = parser.parse_args()
    source = args.source.resolve(strict=True)
    output = args.output.resolve()
    if output.exists():
        parser.error('输出已存在，请选择新文件')
    if output == source or (source.is_dir() and output.is_relative_to(source)):
        parser.error('输出不能覆盖输入，也不能放在源目录内')
    table = args.table.resolve(strict=True)
    if output == table or (table.is_dir() and output.is_relative_to(table)):
        parser.error('输出不能覆盖附加输入，也不能放入附加输入目录')
    print('READING VIEW: historical title profile; nonempty output is not proof of full coverage.', file=_sys.stderr)
    output.parent.mkdir(parents=True, exist_ok=True)
    old_argv = _sys.argv
    _sys.argv = [__file__] + ['--script', str(source), '--dict', str(table), '--out', str(output)]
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
