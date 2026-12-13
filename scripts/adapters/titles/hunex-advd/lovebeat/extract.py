#!/usr/bin/env python3
"""放課後のLove Beat / PS2 / hunex-advd
ADVD/SYS 目录内 ADV_A.BIN 至 ADV_N.BIN
阅读视图；不会生成可写回记录。详见本目录 README。"""
from pathlib import Path as _ResourcePath
import struct, os, sys
SYS = None
ORDER = ['ADV_%s.BIN' % c for c in 'ABCDEFGHIJKLMN']
NAME = {'\\str1': '響', '\\str2': 'ルカ'}
PUA = {'\ue000': '…', '\ue008': '…', '\ue07d': '…', '\ue08c': '…', '\ue091': '…'}

def scan(d):
    """按偏移顺序产出 (op, tag, raw_text)。只认 n == 2+len 的自定界字符串记录。"""
    i, n = (0, len(d))
    while True:
        j = d.find(b'\x03', i)
        if j < 0:
            return
        tag = d[j:j + 2]
        if tag in (b'\x03\x01', b'\x03\xcc'):
            wl = struct.unpack_from('<H', d, j + 2)[0]
            cnt = struct.unpack_from('<H', d, j - 2)[0]
            op0 = struct.unpack_from('<H', d, j - 4)[0]
            ok = cnt == 2 + wl or (cnt == 0 and op0 in (36, 37, 38))
            if ok and 0 < wl < 800 and (j + 4 + wl * 4 <= n):
                raw = d[j + 4:j + 4 + wl * 4].split(b'\x00')[0]
                try:
                    t = raw.decode('cp932')
                except Exception:
                    t = None
                if t is not None:
                    yield (op0, tag, t)
                i = j + 4 + wl * 4
                continue
        i += 1

def clean(t, escaped_nl=False):
    for ch, rep in PUA.items():
        t = t.replace(ch, rep)
    for k, v in NAME.items():
        t = t.replace(k, v)
    if escaped_nl:
        t = t.replace('\\n', '')
    return t.replace('\n', '').replace('\r', '').strip()

def legacy_main(out):
    lines = []
    stat = []
    for fn in ORDER:
        d = _ResourcePath(os.path.join(SYS, fn)).read_bytes()
        nt = no = nc = 0
        for op, tag, t in scan(d):
            if tag == b'\x03\x01' and op == 8:
                s = clean(t)
                nt += 1
            elif tag == b'\x03\x01' and op == 0:
                s = clean(t)
                no += 1
            elif tag == b'\x03\xcc' and op == 38:
                s = clean(t, escaped_nl=True)
                nc += 1
            else:
                continue
            if s:
                lines.append(s)
        stat.append((fn, nt, no, nc))
    with open(out, 'x', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    for fn, a, b, c in stat:
        print('%-12s 台词%5d 选项%4d 扉文%4d' % (fn, a, b, c))
    print('total', len(lines))

def public_main():
    """Explicit-input, exclusive-output entrypoint; never runs at import time."""
    import argparse as _argparse
    import sys as _sys
    from pathlib import Path as _Path
    parser = _argparse.ArgumentParser(description='放課後のLove Beat' + '：同游戏历史阅读视图适配器')
    parser.add_argument('--source', required=True, type=_Path, help='ADVD/SYS 目录内 ADV_A.BIN 至 ADV_N.BIN')
    parser.add_argument('--output', required=True, type=_Path, help='新的 UTF-8 阅读文本；拒绝覆盖和写入源目录')
    args = parser.parse_args()
    source = args.source.resolve(strict=True)
    output = args.output.resolve()
    if output.exists():
        parser.error('输出已存在，请选择新文件')
    if output == source or (source.is_dir() and output.is_relative_to(source)):
        parser.error('输出不能覆盖输入，也不能放在源目录内')
    global SYS
    SYS = str(source)
    print('READING VIEW: historical title profile; nonempty output is not proof of full coverage.', file=_sys.stderr)
    output.parent.mkdir(parents=True, exist_ok=True)
    old_argv = _sys.argv
    _sys.argv = [__file__] + [str(output), str(source)]
    try:
        legacy_main(str(output))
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
