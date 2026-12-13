#!/usr/bin/env python3
"""ラスト・エスコート 〜深夜の黒蝶物語〜 / PS2 / vml-fpk
本作 DATA/ADV.FPK；VML EUC-JP 文本编码
历史阅读视图；详见README，非原生写回输入。"""
from pathlib import Path as _ResourcePath
import struct, sys, re
SURNAME = '作上'
GIVEN = '明里'
SKIP = {'シャンパンコール中！□ボタンのスキップに注意して下さい。'}

def read_fpk(path):
    d = _ResourcePath(path).read_bytes()
    if len(d) < 32:
        raise ValueError('truncated FPK header')
    count = struct.unpack_from('<I', d, 0)[0]
    if count > (len(d) - 32) // 32:
        raise ValueError('invalid FPK table count')
    entries = []
    ranges = []
    for i in range(count):
        pos = 32 + i * 32
        name = d[pos:pos + 16].rstrip(b'\x00').decode('ascii')
        size, offset = struct.unpack_from('<II', d, pos + 16)
        if not name or offset < 32 + count * 32 or offset + size > len(d):
            raise ValueError('FPK member outside file')
        if name in {e[0] for e in entries}:
            raise ValueError('duplicate FPK member')
        entries.append((name, offset, size))
        if size:
            ranges.append((offset, offset + size))
    for before, after in zip(sorted(ranges), sorted(ranges)[1:]):
        if before[1] > after[0]:
            raise ValueError('overlapping FPK payload')
    return (d, entries)

def euc(buf):
    return bytes((b | 128 for b in buf)).decode('euc_jp', 'strict')

def find_ops(b):
    out, i = ([], 0)
    while True:
        j = b.find(b'\x00\xff', i)
        if j < 0 or j < 2:
            break
        out.append((j - 2, b[j - 2] | b[j - 1] << 8))
        i = j + 2
    return out

def boxes(b, flushed=None):
    """→ [文本(合并后)]，一个 66..(6F|6D) 枠 = 一条（= 一次点击）
    ★ 0x6F 与 0x6D 都是枠終了（6D 少見：E0000 开场那种「无 6F」的段用它收尾）"""
    res, cur, pend = ([], None, [])
    pos = find_ops(b)
    for i, (p, op) in enumerate(pos):
        nxt = pos[i + 1][0] if i + 1 < len(pos) else len(b)
        arg = b[p + 4:nxt]
        if op == 102:
            if pend:
                res.extend((x for x in pend if x.strip(' \u3000')))
                pend = []
            if cur:
                t = ''.join(cur).strip(' \u3000')
                if t:
                    res.append(t)
                if flushed is not None:
                    flushed.append(t)
            cur = []
        elif op == 104:
            if cur is None:
                cur = []
            L = arg[0] if arg else 0
            cur.append(euc(arg[1:1 + L]))
        elif op == 106:
            if cur is None:
                cur = []
            cur.append(SURNAME)
        elif op == 107:
            if cur is None:
                cur = []
            cur.append(GIVEN)
        elif op in (111, 109):
            if cur is not None:
                t = ''.join(cur).strip(' \u3000')
                if t:
                    res.append(t)
                cur = None
        elif op == 502:
            L = arg[2] if len(arg) > 2 else 0
            pend.append(euc(arg[3:3 + L]))
        elif op == 503:
            res.extend((x for x in pend if x.strip(' \u3000')))
            pend = []
    if cur:
        t = ''.join(cur).strip(' \u3000')
        if t:
            res.append(t)
    if pend:
        res.extend((x for x in pend if x.strip(' \u3000')))
    return res

def order_key(nm):
    """顺序：E####（本编事件，序章 E0000 起，编号序）→ NN_S9xxx（各章会话）→ S####（個別場面）
    → EVE##（イベント短編）→ ED##（各角色 3 结局）
    ★ ROM 内无跨文件顺序表（推进靠 flag/存档驱动），此处按族+编号序，报告里注明。"""
    m = re.match('^E(\\d{4})([A-Z]?)\\.VML$', nm)
    if m:
        return (0, int(m.group(1)), m.group(2))
    m = re.match('^(\\d\\d)_S(\\d{4})\\.VML$', nm)
    if m:
        return (1, int(m.group(1)), m.group(2))
    m = re.match('^S(\\d{4})\\.VML$', nm)
    if m:
        return (2, int(m.group(1)), '')
    m = re.match('^EVE(\\d\\d)\\.VML$', nm)
    if m:
        return (3, int(m.group(1)), '')
    m = re.match('^ED(\\d\\d)\\.VML$', nm)
    if m:
        return (4, int(m.group(1)), '')
    return (9, 0, nm)

def legacy_main():
    fpk, out = (sys.argv[1], sys.argv[2])
    d, ent = read_fpk(fpk)
    vmls = sorted([(nm, off, sz) for nm, off, sz in ent if nm.endswith('.VML')], key=lambda x: order_key(x[0]))
    lines, stat = ([], {})
    for nm, off, sz in vmls:
        bs = [x for x in boxes(d[off:off + sz]) if x not in SKIP]
        stat[nm] = len(bs)
        lines.extend(bs)
    with open(out, 'x', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('files', len(vmls), 'lines', len(lines), 'chars', sum((len(x) for x in lines)))
    print('sample:', lines[:3])
    over = [x for x in lines if len(x) > 54]
    print('over54', len(over), over[:3])

def public_main():
    """Explicit-input, exclusive-output entrypoint; never runs at import time."""
    import argparse as _argparse
    import sys as _sys
    from pathlib import Path as _Path
    parser = _argparse.ArgumentParser(description='ラスト・エスコート 〜深夜の黒蝶物語〜' + '：同游戏历史阅读视图适配器')
    parser.add_argument('--source', required=True, type=_Path, help='本作 DATA/ADV.FPK；VML EUC-JP 文本编码')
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
