#!/usr/bin/env python3
"""BinaryStar / PSV / stcm2l
脚本目录及 database/data 字典目录；v1.01 资源布局
阅读视图；不会生成可写回记录。详见本目录 README。"""
from pathlib import Path as _ResourcePath
import os
import re
import sys
import glob
import struct
import io
HERO_SURNAME = 'ソラノ'
HERO_GIVEN = 'フウ'
TEXT_OP = 1210
WAIT_OP = 1211
NAME_OP = 1212
TITLE_OP = 1216
OPT_OP = 1231
CG_OPS = (50772, 50788)
RE_COLOR = re.compile('#Color\\[\\d+\\]')
RE_NAME = re.compile('#Name\\[(\\d)\\]')
RE_CTRL = re.compile('[\\x00-\\x08\\x0b-\\x1f\\x7f]')
FILE_ORDER = [('01-kyoutu', ('100', '101')), ('02-yun', None), ('03-reira', None), ('04-mikuto', None), ('05-chikai', None), ('06-izuki', None), ('07-ode', None)]
SKIP = {'00-init', '9-check', '11-scene'}

def A4(n):
    return n + 3 & ~3

def parse(d):
    if len(d) < 64 or not d.startswith(b'STCM2L'):
        raise ValueError('not a supported STCM2L file')
    marker = d.find(b'CODE_START_\x00')
    if marker < 64:
        raise ValueError('missing STCM2L CODE_START_ marker')
    pos = marker + 12
    export_end = struct.unpack_from('<I', d, 32)[0]
    end = export_end if export_end else len(d)
    if end < pos or end > len(d):
        raise ValueError('STCM2L code/export boundary outside file')
    out = []
    while pos < end:
        if pos + 16 > end:
            raise ValueError('truncated STCM2L instruction header at %x' % pos)
        ic, op, argc, size = struct.unpack_from('<4I', d, pos)
        if size < 16 or size % 4 or pos + size > end or (argc > 256) or (16 + 12 * argc > size):
            raise ValueError('invalid STCM2L instruction extent/parameter count at %x' % pos)
        out.append((pos, ic, op, argc, size))
        pos += size
    if pos != end:
        raise ValueError('unconsumed STCM2L code bytes')
    return out

def rec(d, addr):
    """文本记录 [0][L/4][1][L][cp932]"""
    if addr < 0 or addr + 16 > len(d):
        return None
    a, b, c, L = struct.unpack_from('<4I', d, addr)
    if c != 1 or b != L // 4 or (not 0 < L <= 32768) or (addr + 16 + L > len(d)):
        return None
    try:
        return d[addr + 16:addr + 16 + L].split(b'\x00')[0].decode('cp932')
    except Exception:
        return None

def param(d, p, np_, ln, k):
    if k >= np_:
        return None
    q = struct.unpack_from('<I', d, p + 16 + 12 * k)[0]
    if not p <= q < p + ln:
        return None
    return rec(d, q)

def clean(s):
    s = RE_COLOR.sub('', s)
    s = RE_NAME.sub(lambda m: HERO_SURNAME if m.group(1) == '1' else HERO_GIVEN if m.group(1) == '2' else '', s)
    s = RE_CTRL.sub('', s)
    return s.strip('\u3000 ').rstrip() if s.strip() else s

def join_parts(parts):
    """同框多段合并：续段行首全角空格（排版缩进）去掉。"""
    out = ''
    for i, s in enumerate(parts):
        s = s.lstrip('\u3000 ') if i else s.lstrip('\u3000 ')
        out += s
    return out.strip()

def required_param(d, p, np_, ln, k):
    if k >= np_ or p + 16 + 12 * np_ > p + ln:
        raise ValueError('missing required text parameter at %x' % p)
    address = struct.unpack_from('<I', d, p + 16 + 12 * k)[0]
    if address < p + 16 + 12 * np_ or address + 16 > p + ln:
        raise ValueError('required text reference outside instruction at %x' % p)
    a, words, kind, length = struct.unpack_from('<4I', d, address)
    if a != 0 or kind != 1 or length == 0 or length % 4 or (words != length // 4) or (address + 16 + length > p + ln):
        raise ValueError('invalid required text record at %x' % address)
    raw = d[address + 16:address + 16 + length]
    if b'\x00' not in raw:
        raise ValueError('unterminated required text at %x' % address)
    return raw.split(b'\x00', 1)[0].decode('cp932')

def extract_file(path):
    d = _ResourcePath(path).read_bytes()
    lines = []
    buf = []
    for p, ic, op, np_, ln in parse(d):
        if op == TEXT_OP and ic == 0:
            s = required_param(d, p, np_, ln, 0)
            if s is not None:
                buf.append(clean(s))
        elif op in CG_OPS:
            seg = [param(d, p, np_, ln, k) for k in (1, 2, 3)]
            seg = [clean(x) for x in seg if x]
            if seg:
                buf.append(join_parts(seg))
        elif op == WAIT_OP:
            if buf:
                t = join_parts(buf)
                if t:
                    lines.append(t)
            buf = []
        elif op == NAME_OP:
            if buf:
                t = join_parts(buf)
                if t:
                    lines.append(t)
            buf = []
        elif op == TITLE_OP:
            if buf:
                t = join_parts(buf)
                if t:
                    lines.append(t)
            buf = []
            s = required_param(d, p, np_, ln, 0)
            if s:
                lines.append(clean(s))
        elif op == 1052:
            if buf:
                t = join_parts(buf)
                if t:
                    lines.append(t)
            buf = []
        elif op == OPT_OP or (ic == 1 and op == 54056):
            if buf:
                t = join_parts(buf)
                if t:
                    lines.append(t)
            buf = []
            s = required_param(d, p, np_, ln, 0)
            if s:
                lines.append(clean(s))
    if buf:
        t = join_parts(buf)
        if t:
            lines.append(t)
    return lines

def _gbnb(d):
    """表尾 GBNB 元数据 -> (rows, rowsize, colsize, tableoff, ncols2, dataoff)"""
    i = d.rfind(b'GBNB')
    if i < 0:
        return None
    v = struct.unpack_from('>11I', d, i + 4)
    return dict(rows=v[5], rowsize=v[6], ncols=v[7], taboff=v[8], rows2=v[9], dataoff=v[10])

def load_dict(gbin_dir):
    it = _ResourcePath(os.path.join(gbin_dir, 'dbXlsDictItem.gbin')).read_bytes()
    ex = _ResourcePath(os.path.join(gbin_dir, 'dbXlsDictExpl.gbin')).read_bytes()
    words = {}
    for r in range(_gbnb(it)['rows']):
        row = struct.unpack_from('>6I', it, r * 24)
        iid, off = (row[0], row[3])
        q = 3056 + off
        if q >= len(it):
            continue
        e = it.find(b'\x00', q)
        words[iid] = it[q:e].decode('cp932', 'strict')
    texts = {}
    for i in range(_gbnb(ex)['rows']):
        idx, off = struct.unpack_from('>II', ex, i * 8)
        q = 1024 + off
        if q >= len(ex):
            continue
        e = ex.find(b'\x00', q)
        texts[idx] = ex[q:e].decode('cp932', 'strict')
    out = []
    for iid in sorted(words):
        if iid in texts:
            body = texts[iid].replace('#n', '')
            out.append('【%s】%s' % (words[iid], body))
    return out

def legacy_main():
    root = sys.argv[1]
    out_path = sys.argv[2]
    gbin = sys.argv[3]
    all_lines = []
    stat = []
    for sub, only in FILE_ORDER:
        d0 = os.path.join(root, sub)
        if not os.path.isdir(d0):
            continue
        for f in sorted(glob.glob(os.path.join(d0, '*.DAT')), key=lambda x: int(os.path.basename(x)[:-4])):
            base = os.path.basename(f)[:-4]
            if only and base not in only:
                continue
            if sub == '05-chikai' and base in ('580', '590'):
                continue
            lines = extract_file(f)
            stat.append((sub, base, len(lines)))
            all_lines.extend(lines)
    dict_lines = load_dict(gbin)
    if dict_lines:
        all_lines.extend(dict_lines)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, 'x', encoding='utf-8-sig', newline='\n') as o:
        o.write('\n'.join(all_lines) + '\n')
    print('files:', len(stat), 'lines:', len(all_lines), 'dict:', len(dict_lines))
    for s in stat:
        print('  %-10s %-5s %d' % s)

def public_main():
    """Explicit-input, exclusive-output entrypoint; never runs at import time."""
    import argparse as _argparse
    import sys as _sys
    from pathlib import Path as _Path
    parser = _argparse.ArgumentParser(description='BinaryStar' + '：同游戏历史阅读视图适配器')
    parser.add_argument('--source', required=True, type=_Path, help='脚本目录及 database/data 字典目录；v1.01 资源布局')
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
    _sys.argv = [__file__] + [str(source), str(output), str(table)]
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
