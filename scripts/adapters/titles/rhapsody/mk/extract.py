#!/usr/bin/env python3
"""マール王国の人形姫 / NS / rhapsody
rhapsody.vfs 解包得到的 TOWN2J.PAK
阅读视图；不会生成可写回记录。详见本目录 README。"""
from pathlib import Path as _ResourcePath
import struct
import sys
SIZE_MIN = 4
BOX_LINES = 3
NAME_MACRO = 'J1'
NAME_DEFAULT = 'コルネット'
HDR_MAX = 40

def is_jp(t):
    if any(('｡' <= c <= 'ﾟ' for c in t)):
        return False
    kana = sum((1 for c in t if '\u3040' <= c <= 'ヿ'))
    if kana:
        return True
    return len(t) >= 2 and all(('一' <= c <= '鿿' or c in '、。「」！？…ー～―（）『』' for c in t))

def parse_rec(d, p, total):
    """返回记录文本；空文本记录返回 ''；结构不符返回 None。

    头布局：[u16 size][u16 A][u16 B][4B flags][k×u16]
    头内 u16 恒 < 0x2000（高字节 ≤0x1F），而 cp932 尾字节恒 ≥0x40
    ⇒ 从 p+10 起按 2 字节步进，直到「高字节 ≥0x40」处即正文起点。
    """
    end = p + total
    if end > len(d):
        return None
    if d[end - 1] != 0:
        return None
    i = end - 1
    while i > p and d[i] == 0:
        i -= 1
    if i <= p + 4:
        return ''
    z = i + 1
    total = end - p
    f1 = d[p + 7]
    f3 = d[p + 9]
    hl = 10 + 2 * (3 + f1 + (1 if f3 == 2 else 0))
    if hl < total and d[p + hl - 1] == 0:
        try:
            t = d[p + hl:z].decode('cp932')
        except Exception:
            t = None
        if t is not None and (not any((ord(c) < 32 for c in t))):
            return t
    first = None
    q = p + 10
    for _ in range(16):
        if q + 1 >= z:
            break
        try:
            t = d[q:z].decode('cp932')
        except Exception:
            q += 2
            continue
        if t and (not any((ord(c) < 32 for c in t))):
            if first is None:
                first = t
            b0 = d[q]
            if 129 <= b0 <= 159 or 224 <= b0 <= 252 or d[q:q + 2] == b'J1':
                return t
        q += 2
    if first is None and d[i] == 2 and (d[i + 1] == 0):
        return ''
    return first

def _rec(d, p):
    """p 处若为合法记录返回 (total, text)，否则 None。"""
    N = len(d)
    if p + 6 >= N:
        return None
    size = d[p] | d[p + 1] << 8
    if not SIZE_MIN <= size <= 16384:
        return None
    total = size * 2
    if p + total > N or d[p + total - 1] != 0:
        return None
    t = parse_rec(d, p, total)
    if t is None:
        return None
    return (total, t)

def _try(d, p):
    """p 处若为合法记录返回 (total, text)。"""
    N = len(d)
    if p + 6 >= N:
        return None
    size = d[p] | d[p + 1] << 8
    if not SIZE_MIN <= size <= 16384:
        return None
    total = size * 2
    if p + total > N or d[p + total - 1] != 0:
        return None
    t = parse_rec(d, p, total)
    if t is None:
        return None
    return (total, t)

def walk(d):
    """两路扫描后取并集，最大化覆盖：
    (a) 跳跃式：命中即按 size 跳（快，覆盖连续文本区）
    (b) 逐 2 字节：不漏任何起点（慢一些，但保证覆盖）
    最后统一做「连续成链」过滤，剔除二进制区孤立误配。"""
    N = len(d)
    found = {}
    p = 0
    while p + 6 < N:
        r = _try(d, p)
        if r:
            found[p] = r
            p += r[0]
        else:
            p += 2
    p = 0
    while p + 6 < N:
        r = _try(d, p)
        if r:
            found[p] = r
            p += 2
        else:
            p += 2
    starts = set(found)
    ends = {o + found[o][0] for o in found}
    chains = []
    for o in sorted(found):
        has_pred = o in ends
        if has_pred:
            continue
        cur = []
        q = o
        while q in found:
            cur.append(q)
            q = q + found[q][0]
        if len(cur) >= 2:
            chains.append(cur)
    chains.sort(key=lambda c: -len(c))
    taken = []
    chosen = {}
    for c in chains:
        for q in c:
            r0, r1 = (q, q + found[q][0])
            if any((not (r1 <= a0 or r0 >= a1) for a0, a1 in taken)):
                continue
            taken.append((r0, r1))
            chosen[q] = found[q]
    for o in sorted(found):
        if o in chosen:
            continue
        r0, r1 = (o, o + found[o][0])
        if any((not (r1 <= a0 or r0 >= a1) for a0, a1 in taken)):
            continue
        txt = found[o][1]
        kana = sum((1 for ch in txt if '\u3040' <= ch <= 'ヿ'))
        if kana >= 2 and (not any(('｡' <= ch <= 'ﾟ' for ch in txt))):
            taken.append((r0, r1))
            chosen[o] = found[o]
    return [(o, chosen[o][0], chosen[o][1]) for o in sorted(chosen)]

def split_boxes(text):
    """R = 改行；每 BOX_LINES 行 = 一个文本框（同框内改行合并）。"""
    lines = text.split('R')
    boxes = []
    for i in range(0, len(lines), BOX_LINES):
        chunk = lines[i:i + BOX_LINES]
        while chunk and chunk[-1] == '':
            chunk.pop()
        if not chunk:
            continue
        s2 = ''.join(chunk).strip()
        if s2:
            boxes.append(s2)
    return boxes

def legacy_main():
    pak, out = (sys.argv[1], sys.argv[2])
    d = _ResourcePath(pak).read_bytes()
    recs = walk(d)
    rows = []
    for off, total, t in recs:
        for b in split_boxes(t):
            if not is_jp(b):
                continue
            b = b.replace(NAME_MACRO, NAME_DEFAULT)
            k = 0
            while k < len(b) and ord(b[k]) < 128:
                k += 1
            if 0 < k < len(b):
                b = b[k:]
            if is_jp(b):
                rows.append(b)
    with open(out, 'x', encoding='utf-8-sig', newline='\n') as f:
        for r in rows:
            f.write(r + '\n')
    print('records=%d lines=%d' % (len(recs), len(rows)))

def public_main():
    """Explicit-input, exclusive-output entrypoint; never runs at import time."""
    import argparse as _argparse
    import sys as _sys
    from pathlib import Path as _Path
    parser = _argparse.ArgumentParser(description='マール王国の人形姫' + '：同游戏历史阅读视图适配器')
    parser.add_argument('--source', required=True, type=_Path, help='rhapsody.vfs 解包得到的 TOWN2J.PAK')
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
