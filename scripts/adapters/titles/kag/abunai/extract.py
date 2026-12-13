#!/usr/bin/env python3
"""アブナイ恋の捜査室 / PSP / kag
已解包的 .ks 剧本目录；message/select DSL
阅读视图；不会生成可写回记录。详见本目录 README。"""
from pathlib import Path as _ResourcePath
import os
import re
import sys
FAMILY = '櫻井'
GIVEN = '翼'
SKIP_FILES = {'test00.ks', 'test01.ks', 'test02.ks', 'test03.ks', 'test04.ks', 'test05.ks', 'test06.ks', 'dbglovecheck.ks', 'endroll_h.ks', 'endroll_n.ks', 'endroll_b.ks', 'op_movie.ks'}
CHAR_ORDER = ['akechi', 'fujimori', 'ani', 'hozumi', 'kisaragi', 'ogasawara', 'onose']

def order_key(fn):
    base = fn[:-3]
    if base == 'prologue':
        return (0, 0, 0, 0, base)
    if base.startswith('prologue'):
        return (0, 0, int(base[8:]), 0, base)
    if base == 'op01':
        return (0, 1, 0, 0, base)
    if base == 'op02':
        return (2, 0, 0, 0, base)
    m = re.match('^([a-z]+)(\\d\\d)_(\\d\\d)([a-z]?)(_omake)?$', base)
    if m:
        who, season, num, suf, omake = m.groups()
        w = CHAR_ORDER.index(who) if who in CHAR_ORDER else 90
        sufv = {'': 0, 'n': 1, 'b': 2, 'h': 3}.get(suf, 9)
        return (1 if season == '01' else 3, w, int(num), sufv * 10 + (1 if omake else 0), base)
    if base.startswith('mini'):
        return (4, 0, 0, 0, base)
    return (5, 0, 0, 0, base)

def parse_body(body):
    body = re.sub('\\[br\\s*/?\\]', '', body, flags=re.I)
    body = re.sub('\\[PRINT\\s+value="FAMILYNAME"\\s*/?\\]', FAMILY, body, flags=re.I)
    body = re.sub('\\[PRINT\\s+value="FIRSTNAME"\\s*/?\\]', GIVEN, body, flags=re.I)
    body = re.sub('\\[[^\\[\\]]*\\]', '', body)
    parts = [p.strip() for p in body.split('\n')]
    s = ''.join((p for p in parts if p))
    s = s.replace('\u3000', '\u3000').strip()
    return s
TOKEN = re.compile('\\[message\\b([^\\]]*)\\](.*?)\\[/message\\]|\\[select\\b([^\\]]*)\\]', re.I | re.S)

def extract_file(path):
    raw = _ResourcePath(path).read_bytes().decode('cp932', 'strict')
    lines = []
    for ln in raw.split('\n'):
        if ln.lstrip().startswith(';'):
            continue
        lines.append(ln)
    text = '\n'.join(lines)
    out = []
    for m in TOKEN.finditer(text):
        if m.group(2) is not None:
            s = parse_body(m.group(2))
        else:
            w = re.search('word="([^"]*)"', m.group(3))
            s = w.group(1).strip() if w else ''
            s = re.sub('\\[[^\\[\\]]*\\]', '', s).strip()
        if s:
            out.append(s)
    return out

def legacy_main():
    src, dst = (sys.argv[1], sys.argv[2])
    files = sorted(os.listdir(src), key=order_key)
    lines = []
    stat = []
    for fn in files:
        if not fn.endswith('.ks') or fn in SKIP_FILES:
            continue
        got = extract_file(os.path.join(src, fn))
        stat.append((fn, len(got)))
        lines.extend(got)
    os.makedirs(os.path.dirname(dst) or '.', exist_ok=True)
    with open(dst, 'x', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('files %d, lines %d, chars %d' % (len(stat), len(lines), sum((len(x) for x in lines))))
    print('empty files:', [s for s in stat if s[1] == 0][:10])

def public_main():
    """Explicit-input, exclusive-output entrypoint; never runs at import time."""
    import argparse as _argparse
    import sys as _sys
    from pathlib import Path as _Path
    parser = _argparse.ArgumentParser(description='アブナイ恋の捜査室' + '：同游戏历史阅读视图适配器')
    parser.add_argument('--source', required=True, type=_Path, help='已解包的 .ks 剧本目录；message/select DSL')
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
