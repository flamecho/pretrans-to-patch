#!/usr/bin/env python3
"""私立ベルばら学園 ～ベルサイユのばらReimagination～ / NS / stcm2l
SCRIPT/*.DAT；本作 UTF-8 STCM2L 命令表
阅读视图；不会生成可写回记录。详见本目录 README。"""
from pathlib import Path as _ResourcePath
import sys, os, glob, re, struct
HERO = '山田'
TEXT = {66468, 66500}
MULTI = {231976, 232008}
CLICK = 500
TITLE = {7680, 7712}
NAME = {68256, 68288}
OPT = {71228, 71196, 71296, 71328, 71356}
RE_SURE = re.compile('^sure\\d+$')
RE_NAME = re.compile('#NAME\\[\\d\\]')
JP = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff]')

def node(d, p):
    """串节点：形状不符即返回 None（记录自定界，永不失步）"""
    n = len(d)
    if not 0 <= p < n - 16:
        return None
    z, t, one, L = struct.unpack_from('<4I', d, p)
    if z != 0 or one != 1 or L % 4 or (not 4 <= L <= 4000) or (p + 16 + L > n):
        return None
    body = d[p + 16:p + 16 + L]
    k = body.find(b'\x00')
    if k <= 0 or k + 1 + 3 & ~3 != L or body[k + 1:].strip(b'\x00'):
        return None
    try:
        return body[:k].decode('utf-8')
    except UnicodeDecodeError:
        return None

def walk(d):
    if len(d) < 64 or not d.startswith(b'STCM2L'):
        raise ValueError('not supported STCM2L')
    marker = d.find(b'CODE_START_')
    if marker < 64:
        raise ValueError('missing CODE_START_')
    o = marker + 16
    boundary = struct.unpack_from('<I', d, 32)[0]
    end = boundary if boundary else len(d)
    if not o <= end <= len(d):
        raise ValueError('invalid code/export extent')
    out = []
    while o < end:
        if o + 12 > end:
            raise ValueError('truncated three-word STCM command')
        op, argc, size = struct.unpack_from('<3I', d, o)
        if size < 12 or size % 4 or o + size > end or (argc > 64) or (12 + argc * 12 > size):
            raise ValueError('invalid three-word STCM command extent/args at %x' % o)
        args = [node(d, struct.unpack_from('<I', d, o + 12 + k * 12)[0]) for k in range(argc)]
        out.append((op, args, argc))
        o += size
    return out

def clean(s):
    s = RE_NAME.sub(HERO, s)
    return ''.join((c for c in s if c >= ' ' or c == '\u3000'))

def add(lst, s):
    s = clean(s)
    if s:
        lst.append(s)

def boxes(instrs):
    out, cur = ([], [])

    def flush():
        if cur:
            out.append(''.join(cur))
            cur.clear()
    for op, a, argc in instrs:
        if op in TEXT:
            if a[0]:
                add(cur, a[0])
        elif op in MULTI:
            g = a[1:4]
            if not any((x for x in g)):
                g = a[0:3]
            for s in g:
                if s:
                    add(cur, s)
        elif op == CLICK:
            flush()
        elif op in TITLE:
            flush()
            if a and a[0]:
                add(out, a[0])
        elif op in OPT:
            txt = [s for s in a if s and (not RE_SURE.match(s)) and JP.search(s) and (s not in ('e', 'd'))]
            flush()
            if txt:
                add(out, txt[0])
    flush()
    return out

def legacy_main():
    src, dst = (sys.argv[1], sys.argv[2])
    stats = '--stats' in sys.argv
    files = sorted(glob.glob(os.path.join(src, '*.DAT')), key=lambda p: int(re.sub('\\D', '', os.path.basename(p)) or 0))
    rows = []
    for f in files:
        name = os.path.basename(f)[:-4]
        if name == 'init' or int(re.sub('\\D', '', name) or 0) >= 10000:
            continue
        d = _ResourcePath(f).read_bytes()
        if not d.startswith(b'STCM2L'):
            continue
        b = boxes(walk(d))
        rows.append(b)
        if stats:
            print('%-8s %5d %s' % (name, len(b), b[0][:40] if b else ''))
    if stats:
        print('TOTAL', sum((len(b) for b in rows)))
        return
    lines = [t for b in rows for t in b]
    with open(dst, 'x', encoding='utf-8-sig', newline='\n') as o:
        o.write('\n'.join(lines) + '\n')
    print('lines', len(lines))

def public_main():
    """Explicit-input, exclusive-output entrypoint; never runs at import time."""
    import argparse as _argparse
    import sys as _sys
    from pathlib import Path as _Path
    parser = _argparse.ArgumentParser(description='私立ベルばら学園 ～ベルサイユのばらReimagination～' + '：同游戏历史阅读视图适配器')
    parser.add_argument('--source', required=True, type=_Path, help='SCRIPT/*.DAT；本作 UTF-8 STCM2L 命令表')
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
