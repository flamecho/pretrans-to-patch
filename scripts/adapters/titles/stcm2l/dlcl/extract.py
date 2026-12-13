#!/usr/bin/env python3
"""DIABOLIK LOVERS CHAOS LINEAGE / NS / stcm2l
script.cpk 已解包的 .dat 目录
阅读视图；不会生成可写回记录。详见本目录 README。"""
from pathlib import Path as _ResourcePath
import os
import struct
import sys
NAME_MAP = {'#NAME[1]': '小森', '#Name[1]': '小森', '#NAME[2]': 'ユイ'}
MACROS = [(k, v) for k, v in NAME_MAP.items()]
KIND_LINE = 1210
KIND_NAME = 1212
KIND_BOX = {1211, 1448}

def read_dat(path):
    """返回 dict：boxes=[(name_id, 文本)]，records=int"""
    d = _ResourcePath(path).read_bytes()
    if d[:6] != b'STCM2L':
        return []
    u = lambda o: struct.unpack_from('<I', d, o)[0]

    def text_of(off, size):
        for k in range(1, 7):
            L = size - 32 - 12 * k
            if L < 0 or L % 4:
                continue
            iL = off + 24 + 12 * k
            if u(iL - 12) != 0 or u(iL - 4) != 1 or u(iL - 8) != L // 4:
                continue
            if u(off + 16) != 1073741824 or u(off + 20) != 1073741824:
                continue
            raw = d[iL + 4:iL + 4 + L].split(b'\x00')[0]
            try:
                s = raw.decode('cp932')
            except UnicodeDecodeError:
                return None
            for k, v in MACROS:
                s = s.replace(k, v)
            return s
        return None
    boxes, cur, nm = ([], [], 0)
    off = 48
    while off < len(d) - 12:
        kind, size = (u(off), u(off + 8))
        if 0 < size <= len(d) - off and size % 4 == 0:
            if kind == KIND_NAME:
                if cur:
                    boxes.append((nm, ''.join(cur)))
                    cur = []
                nm = u(off + 40)
            elif kind == KIND_LINE:
                t = text_of(off, size)
                if t and t.strip('\u3000 ') != '':
                    cur.append(t)
            elif kind in KIND_BOX:
                if cur:
                    boxes.append((nm, ''.join(cur)))
                    cur = []
            off += size
        else:
            off += 4
    if cur:
        boxes.append((nm, ''.join(cur)))
    return boxes

def order_key(fn):
    """start → プロローグ → 各角色（字母序；角色内部 01..15 → ED1 → ED2 → heaven）"""
    stem = fn[:-4]
    if stem == 'start':
        return (0, '')
    if stem.startswith('cl_plorogue'):
        return (1, stem)
    return (2, stem)

def legacy_main(src, out):
    files = sorted((f for f in os.listdir(src) if f.endswith('.dat')), key=order_key)
    lines, stats = ([], [])
    for f in files:
        bs = read_dat(os.path.join(src, f))
        for _nm, t in bs:
            lines.append(t)
        stats.append('%s\t%d' % (f, len(bs)))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, 'x', encoding='utf-8-sig', newline='\n') as fh:
        for ln in lines:
            fh.write(ln + '\n')
    print('脚本 %d / 行 %d / 字节 %d' % (len(files), len(lines), os.path.getsize(out)))
    print('per-file rows:', stats)

def public_main():
    """Explicit-input, exclusive-output entrypoint; never runs at import time."""
    import argparse as _argparse
    import sys as _sys
    from pathlib import Path as _Path
    parser = _argparse.ArgumentParser(description='DIABOLIK LOVERS CHAOS LINEAGE' + '：同游戏历史阅读视图适配器')
    parser.add_argument('--source', required=True, type=_Path, help='script.cpk 已解包的 .dat 目录')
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
        legacy_main(str(source), str(output))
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
