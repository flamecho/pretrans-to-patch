#!/usr/bin/env python3
"""籠の中のアリシス / PC / advhd
Rio.arc；本作 WSC 操作码宽度表
阅读视图；不会生成可写回记录。详见本目录 README。"""
from pathlib import Path as _ResourcePath
import struct
import sys
import os
import re
GENERIC = {3: 7, 6: 5, 8: 2, 10: 1, 12: 3, 34: 4, 38: 2, 69: 4, 71: 2, 73: 3, 79: 4, 81: 5, 82: 2, 116: 2, 130: 3, 131: 1, 132: 1, 139: 1, 226: 1, 184: 3, 48: 4, 78: 4, 98: 1, 133: 2, 134: 2, 136: 3, 137: 1, 138: 1, 140: 3, 142: 1, 188: 4, 189: 2, 190: 1, 229: 1, 74: 6, 75: 20, 177: 5, 104: 9, 101: 8, 103: 8, 102: 22, 76: 8, 99: 3, 185: 3, 100: 8, 166: 1, 25: 5, 77: 13, 208: 9, 40: 5, 255: 8, 180: 12, 228: 2, 118: 17, 1: 10, 168: 16, 11: 2, 5: 2, 112: 8, 41: 4, 181: 7, 85: 1, 187: 1, 44: 12, 141: 1, 4: 0, 114: 1, 179: 2, 169: 1, 230: 2, 13: 7, 120: 8, 121: 1}
STRING = {80: 0, 84: 0, 97: 1, 115: 9, 182: 2, 9: 2, 224: 0, 65: 4, 67: 6, 70: 9, 72: 11, 35: 9, 33: 10, 7: 0, 178: 2, 37: 11, 186: 11, 113: 0}
DOUBLESTRING = {66: 5}
ALLOW_PARTIAL = False
SUB = re.compile('%[A-Za-z]{1,2}')

def rotl8(c, n):
    return (c << n | c >> 8 - n) & 255

def decrypt(b):
    """WSC 每字节 rotl_8(c,6) 还原明文。"""
    return bytes((rotl8(c, 6) for c in b))

def parse_arc(d):
    if len(d) < 4:
        raise ValueError('truncated ext-group archive')
    ng = struct.unpack_from('<I', d, 0)[0]
    if not 0 < ng <= (len(d) - 4) // 12:
        raise ValueError('invalid ext-group count')
    out, extents = ([], [])
    header_end = 4 + 12 * ng
    table_ranges = []
    for g in range(ng):
        tag, cnt, toff = struct.unpack_from('<4sII', d, 4 + g * 12)
        if toff < header_end or toff + cnt * 21 > len(d):
            raise ValueError('entry table outside archive')
        table_ranges.append((toff, toff + cnt * 21))
        ext = tag.split(b'\x00')[0].decode('ascii')
        for k in range(cnt):
            pos = toff + k * 21
            name = d[pos:pos + 13].split(b'\x00')[0].decode('cp932')
            sz, off = struct.unpack_from('<II', d, pos + 13)
            if not name or off < header_end or off + sz > len(d):
                raise ValueError('member outside archive or unnamed')
            out.append((name, sz, off, ext))
            extents.append((off, off + sz))
    ranges = sorted(table_ranges + extents)
    for prev, nxt in zip(ranges, ranges[1:]):
        if prev[1] > nxt[0]:
            raise ValueError('overlapping table/member ranges')
    return out

def _skip_one(b, i):
    """从 i 处按表分派一条指令, 返回新 i；不合规则抛异常。"""
    op = b[i]
    i += 1
    if op in STRING:
        i += STRING[op]
        i = b.index(b'\x00', i) + 1
    elif op in GENERIC:
        i += GENERIC[op]
    elif op in DOUBLESTRING:
        i += DOUBLESTRING[op]
        i = b.index(b'\x00', i) + 1
        i = b.index(b'\x00', i) + 1
    else:
        raise ValueError('unknown sub op %02x' % op)
    if i > len(b):
        raise ValueError('truncated fixed-width sub instruction')
    return i

def walk_text(b):
    """产出 ('narr', text) / ('line', name, text) / ('opt', text)。"""
    i = 0
    n = len(b)
    while i < n:
        op = b[i]
        i += 1
        try:
            if op == 2:
                nch = struct.unpack_from('<H', b, i)[0]
                i += 2
                for _ in range(nch):
                    i += 2
                    e = b.index(b'\x00', i)
                    s1 = b[i:e]
                    i = e + 1
                    i += 3
                    i = _skip_one(b, i)
                    yield ('opt', s1)
            elif op == 65:
                i += STRING[op]
                e = b.index(b'\x00', i)
                s = b[i:e]
                i = e + 1
                yield ('narr', s)
            elif op == 66:
                i += DOUBLESTRING[op]
                e = b.index(b'\x00', i)
                nm = b[i:e]
                i = e + 1
                e = b.index(b'\x00', i)
                s = b[i:e]
                i = e + 1
                yield ('line', nm, s)
            elif op in STRING:
                i += STRING[op]
                i = b.index(b'\x00', i) + 1
            elif op in GENERIC:
                i += GENERIC[op]
            elif op in DOUBLESTRING:
                i += DOUBLESTRING[op]
                i = b.index(b'\x00', i) + 1
                i = b.index(b'\x00', i) + 1
            else:
                raise ValueError('unknown WSC opcode %02x at %x' % (op, i - 1))
            if i > n:
                raise ValueError('truncated fixed-width WSC instruction')
        except (ValueError, IndexError, struct.error) as error:
            raise ValueError('WSC parse failed near %x: %s' % (i, error)) from error

def clean(s):
    """去控制码 %K/%P/%p…; 软换行 \\n 及其后的全角空格缩进合并；去首尾空白。"""
    s = s.replace('%K', '').replace('%P', '').replace('%p', '')
    s = SUB.sub('', s)
    s = re.sub('\\\\n[\\u3000 ]*', '', s)
    s = s.strip(' \u3000\t\r\n')
    return s

def legacy_main():
    if len(sys.argv) < 2:
        print('用法: python alicis_extract.py <Rio.arc> [输出.txt]', file=sys.stderr)
        return 2
    arc = sys.argv[1]
    if len(sys.argv) >= 3:
        out = sys.argv[2]
    else:
        here = os.path.dirname(os.path.abspath(__file__))
        out = os.path.join(os.path.dirname(here), '提取结果', '[PC-JP]籠の中のアリシス.txt')
    d = _ResourcePath(arc).read_bytes()
    ents = parse_arc(d)
    lines = []
    stat = {'narr': 0, 'line': 0, 'opt': 0, 'scripts': 0, 'no_text': 0}
    for name, sz, off, ext in ents:
        if ext != 'WSC':
            continue
        dec = decrypt(d[off:off + sz])
        got = 0
        try:
            decoded_records = list(walk_text(dec))
        except ValueError as error:
            if not ALLOW_PARTIAL:
                raise ValueError('unsupported script %s: %s; use --allow-partial only to skip and disclose it' % (name, error)) from error
            print('PARTIAL: skipped unsupported script %s: %s' % (name, error), file=sys.stderr)
            continue
        for rec in decoded_records:
            if rec[0] == 'narr':
                t = clean(rec[1].decode('cp932', 'strict'))
                if t:
                    lines.append(t)
                    stat['narr'] += 1
                    got += 1
            elif rec[0] == 'line':
                nm = clean(rec[1].decode('cp932', 'strict'))
                t = clean(rec[2].decode('cp932', 'strict'))
                if t:
                    lines.append(nm + t if nm else t)
                    stat['line'] += 1
                    got += 1
            else:
                t = clean(rec[1].decode('cp932', 'strict'))
                if t:
                    lines.append(t)
                    stat['opt'] += 1
                    got += 1
        stat['scripts'] += 1
        if got == 0:
            stat['no_text'] += 1
    with open(out, 'xb') as f:
        f.write(b'\xef\xbb\xbf')
        f.write(('\n'.join(lines) + '\n').encode('utf-8'))
    print('scripts=%d no_text=%d' % (stat['scripts'], stat['no_text']))
    print('narr=%d line=%d opt=%d total_lines=%d' % (stat['narr'], stat['line'], stat['opt'], len(lines)))
    print('written', out)
    return 0

def public_main():
    """Explicit-input, exclusive-output entrypoint; never runs at import time."""
    import argparse as _argparse
    import sys as _sys
    from pathlib import Path as _Path
    parser = _argparse.ArgumentParser(description='籠の中のアリシス' + '：同游戏历史阅读视图适配器')
    parser.add_argument('--source', required=True, type=_Path, help='Rio.arc；本作 WSC 操作码宽度表')
    parser.add_argument('--output', required=True, type=_Path, help='新的 UTF-8 阅读文本；拒绝覆盖和写入源目录')
    parser.add_argument('--allow-partial', action='store_true', help='显式允许跳过不支持的 WSC 脚本，并在 stderr 列明；不代表完整覆盖')
    args = parser.parse_args()
    global ALLOW_PARTIAL
    ALLOW_PARTIAL = args.allow_partial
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
