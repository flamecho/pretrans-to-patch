#!/usr/bin/env python3
"""天使のプレゼント マール王国物語 / NS / rhapsody
本作 talk.dat 与 script.dat
阅读视图；不会生成可写回记录。详见本目录 README。"""
from pathlib import Path as _ResourcePath
import re, struct, sys
ICON = re.compile('\\|[0-9]')
TALK_DATA = 201424
SCRIPT_OP = 50
BOX_LINES = 3

def load(path):
    return _ResourcePath(path).read_bytes()

def talk_boxes(d):
    """按「文本槽 + 换页标记」还原成框，返回 [(框文本, 行数, 数据偏移)]。"""
    dat = d[TALK_DATA:]
    n = len(dat)
    boxes = []
    cur = []
    cur_n = 0
    start = None
    prev_end = -1
    i = 0
    while i < n - 4:
        if dat[i] != 1:
            i += 1
            continue
        j = i + 1
        ok = True
        while j < n and dat[j] != 0:
            b = dat[j]
            if 129 <= b <= 159 or 224 <= b <= 252:
                j += 2
            elif 32 <= b < 127:
                j += 1
            else:
                ok = False
                break
        if not ok or j >= n:
            i += 1
            continue
        try:
            t = dat[i + 1:j].decode('cp932')
        except Exception:
            i += 1
            continue
        forced = i != prev_end
        if t and any(('\u3040' <= c <= 'ヿ' or '一' <= c <= '鿿' for c in t)):
            if forced and cur:
                boxes.append((''.join(cur), cur_n, start))
                cur, cur_n = ([], 0)
            if not cur:
                start = i + 1
            cur.append(ICON.sub('', t))
            cur_n += 1
            if cur_n == BOX_LINES:
                boxes.append((''.join(cur), cur_n, start))
                cur, cur_n = ([], 0)
            prev_end = j + 1
        i = j + 1
    if cur:
        boxes.append((''.join(cur), cur_n, start))
    return boxes

def script_slots(d):
    """script.dat：`32 <u8 L> <正文> 00`，返回 [(起点, 终点, 文本)]。"""
    n = len(d)
    out = []
    i = 0
    while i < n - 3:
        if d[i] == SCRIPT_OP:
            L = d[i + 1]
            end = i + 2 + L
            if 3 <= L <= 255 and end <= n and (d[end - 1] == 0):
                try:
                    t = d[i + 2:end - 1].decode('cp932')
                except Exception:
                    t = None
                if t and (not any((ord(c) < 32 for c in t))):
                    out.append((i, end, ICON.sub('', t)))
                    i = end
                    continue
        i += 1
    return out

def script_boxes(slots):
    """同一框 = 相邻（中间无其它指令）的连续 `32` 槽；有指令插入即换框。
    实测：旁白三连 `32` 之间无字节 ⇒ 同框；地图名之间夹着 `4d 03 …` ⇒ 各自成框。"""
    out = []
    cur = []
    for k, (a, b, t) in enumerate(slots):
        if cur and a != slots[k - 1][1]:
            s = ''.join(cur).strip()
            if s:
                out.append(s)
            cur = []
        cur.append(t)
    if cur:
        s = ''.join(cur).strip()
        if s:
            out.append(s)
    return out

def legacy_main():
    talk, script, dst = (sys.argv[1], sys.argv[2], sys.argv[3])
    boxes = talk_boxes(load(talk))
    rows = [b[0] for b in boxes]
    with open(dst, 'x', encoding='utf-8-sig', newline='\n') as f:
        for r in rows:
            f.write(r + '\n')
    print('talk: boxes=%d lines=%d' % (len(boxes), sum((b[1] for b in boxes))))
    slots = script_slots(load(script))
    sb = script_boxes(slots)
    with open(dst, 'a', encoding='utf-8', newline='\n') as f:
        for r in sb:
            f.write(r + '\n')
    print('script: slots=%d boxes=%d' % (len(slots), len(sb)))
    print('total output lines=%d' % (len(rows) + len(sb)))

def public_main():
    """Explicit-input, exclusive-output entrypoint; never runs at import time."""
    import argparse as _argparse
    import sys as _sys
    from pathlib import Path as _Path
    parser = _argparse.ArgumentParser(description='天使のプレゼント マール王国物語' + '：同游戏历史阅读视图适配器')
    parser.add_argument('--source', required=True, type=_Path, help='本作 talk.dat 与 script.dat')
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
    _sys.argv = [__file__] + [str(source), str(table), str(output)]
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
