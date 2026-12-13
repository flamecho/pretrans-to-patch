#!/usr/bin/env python3
"""リトルプリンセス マール王国の人形姫２ / NS / rhapsody
本作 message.bin；可另传日记/观察笔记文本
阅读视图；不会生成可写回记录。详见本目录 README。"""
from pathlib import Path as _ResourcePath
import struct, sys
REC_MIN = 8
REC_MAX = 8192
BOX_LINES = 3
CODES = ('%v', '%3')

def walk(d):
    """按 u16 总长链式走；不合规就 +1 重同步。返回 [(off, rec)]。"""
    N = len(d)
    out = []
    p = 0
    miss = 0
    while p + 4 <= N:
        sz = struct.unpack_from('<H', d, p)[0]
        if REC_MIN <= sz <= REC_MAX and p + sz <= N:
            out.append((p, d[p:p + sz]))
            p += sz
            miss = 0
        else:
            p += 1
            miss += 1
            if miss > 400:
                break
    return out
OPBYTES = set(b'\x01\x02\x03\x05\x07\t\x0b\r\x1f')

def text_slot(rec):
    """记录内唯一的文本槽。

    两种前缀形态都存在（同一引擎里两条写文本的路径）：
        A: `01 <u16 L> <正文>`            —— 无 id 的叙述行
        B: `03 <u16 id> <u16 L> <正文>`   —— 带 id 的台词行
    两者共通的不变量：**u16 L 紧跟正文，L = 正文字节数 + 2**。

    判法：在全记录里找所有满足不变量、且正文结束处正好落在操作码字节上的候选，
    只留「极大」候选（不被别的候选包含）⇒ 实测 7,062 条里 **6,239 条恰好 1 个、0 条 2 个以上**。
    """
    n = len(rec)
    out = []
    for i in range(6, n - 5):
        L = rec[i] | rec[i + 1] << 8
        if L < 6 or i + L > n:
            continue
        try:
            t = rec[i + 2:i + L].decode('cp932')
        except Exception:
            continue
        if not t or any((ord(c) < 32 for c in t)):
            continue
        if i + L < n and rec[i + L] not in OPBYTES:
            continue
        out.append((i, L, t))
    keep = [(i, L, t) for i, L, t in out if not any((i2 < i and i2 + L2 >= i + L for i2, L2, _ in out))]
    uniq = {}
    for i, L, t in keep:
        uniq.setdefault(i, t)
    vals = list(uniq.values())
    return vals[0] if len(vals) == 1 else None

def boxes(text):
    for c in CODES:
        text = text.replace(c, '')
    lines = text.split('%n')
    out = []
    for i in range(0, len(lines), BOX_LINES):
        chunk = lines[i:i + BOX_LINES]
        s = ''.join(chunk).strip()
        if s:
            out.append(s)
    return out

def extract(path):
    d = _ResourcePath(path).read_bytes()
    recs = walk(d)
    rows = []
    nslot = 0
    for off, rec in recs:
        t = text_slot(rec)
        if not t:
            continue
        nslot += 1
        rows.extend(boxes(t))
    return (recs, nslot, rows)

def load_book(path):
    """日記 / 観察ノート 的 TSV（col0=页号, col1=x, col2=y, col3=正文）。

    首行是表头；col0 有值的行 = 新条目（含【見出し語】），col0 空的行 = 同页续行。
    一页 = 一次显示 ⇒ 每条并入一行（同上「框内换行合并」口径）。
    """
    import io
    rows = []
    cur = []
    for line in io.open(path, encoding='utf-8', newline='').read().split('\r\n'):
        if not line.strip():
            continue
        col = line.split('\t')
        if len(col) < 4:
            continue
        if col[0].strip() in ('da#', 'page'):
            continue
        if col[0].strip():
            if cur:
                rows.append(''.join(cur).strip())
            cur = [col[3]]
        elif cur:
            cur.append(col[3])
    if cur:
        rows.append(''.join(cur).strip())
    return [r for r in rows if r]

def legacy_main():
    src, dst = (sys.argv[1], sys.argv[2])
    recs, nslot, rows = extract(src)
    with open(dst, 'x', encoding='utf-8-sig', newline='\n') as f:
        for r in rows:
            f.write(r + '\n')
    print('records=%d slots=%d lines=%d' % (len(recs), nslot, len(rows)))
    if len(sys.argv) > 3:
        for extra in sys.argv[3:]:
            b = load_book(extra)
            with open(dst, 'a', encoding='utf-8', newline='\n') as f:
                for r in b:
                    f.write(r + '\n')
            print('  + %s: %d 行' % (extra.split('/')[-1], len(b)))

def public_main():
    """Explicit-input, exclusive-output entrypoint; never runs at import time."""
    import argparse as _argparse
    import sys as _sys
    from pathlib import Path as _Path
    parser = _argparse.ArgumentParser(description='リトルプリンセス マール王国の人形姫２' + '：同游戏历史阅读视图适配器')
    parser.add_argument('--source', required=True, type=_Path, help='本作 message.bin；可另传日记/观察笔记文本')
    parser.add_argument('--output', required=True, type=_Path, help='新的 UTF-8 阅读文本；拒绝覆盖和写入源目录')
    parser.add_argument('--appendix', action='append', default=[], type=_Path, help='可重复传入日记/观察笔记文本')
    args = parser.parse_args()
    source = args.source.resolve(strict=True)
    output = args.output.resolve()
    if output.exists():
        parser.error('输出已存在，请选择新文件')
    if output == source or (source.is_dir() and output.is_relative_to(source)):
        parser.error('输出不能覆盖输入，也不能放在源目录内')
    appendices = [p.resolve(strict=True) for p in args.appendix]
    if output in appendices:
        parser.error('输出不能覆盖附录输入')
    print('READING VIEW: historical title profile; nonempty output is not proof of full coverage.', file=_sys.stderr)
    output.parent.mkdir(parents=True, exist_ok=True)
    old_argv = _sys.argv
    _sys.argv = [__file__] + [str(source), str(output)] + [str(p) for p in appendices]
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
