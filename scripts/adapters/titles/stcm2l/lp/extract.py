#!/usr/bin/env python3
"""DIABOLIK LOVERS LUNATIC PARADE / PSV / stcm2l
递归 SCRIPT 目录 + 本作固定布局选择肢 .gbin 表
阅读视图；不会生成可写回记录。详见本目录 README。"""
from pathlib import Path as _ResourcePath
import os
import re
import struct
import sys
CLICK = 500
JP = re.compile('[\\u3040-\\u30ff]')
KW = re.compile('#[A-Za-z][A-Za-z0-9_]*\\[[^\\]]*\\]')
NAME = {'#Name[1]': '小森', '#Name[2]': 'ユイ'}

def instrs(d):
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
        out.append((pos, op, argc, size))
        pos += size
    if pos != end:
        raise ValueError('unconsumed STCM2L code bytes')
    return out
PUNCT_MAP = str.maketrans({'ゝ': '!!', 'ゞ': '!?'})

def fix_punct(s):
    return None if s is None else s.translate(PUNCT_MAP)

def rec(d, p0):
    if not 16 <= p0 <= len(d) - 16:
        return None
    a, b, c, L = struct.unpack_from('<IIII', d, p0)
    if b != L // 4 or c != 1 or L <= 0 or (p0 + 16 + L > len(d)):
        return None
    try:
        return fix_punct(d[p0 + 16:p0 + 16 + L].split(b'\x00')[0].decode('cp932'))
    except UnicodeDecodeError:
        return None

def params(d, o, np_):
    return [struct.unpack_from('<I', d, o + 16 + 12 * k)[0] for k in range(np_)]

def load_select(path, base, rows, stride):
    d = _ResourcePath(path).read_bytes()

    def s(off):
        p = base + off
        e = d.find(b'\x00', p)
        return d[p:e].decode('cp932')
    out = {}
    order = []
    for i in range(rows):
        o = i * stride
        gid = s(struct.unpack_from('>I', d, o)[0])
        txt = s(struct.unpack_from('>I', d, o + 4)[0])
        if gid not in out:
            out[gid] = []
            order.append(gid)
        out[gid].append(txt)
    return out

def clean(t):
    for k, v in NAME.items():
        t = t.replace(k, v)
    return KW.sub('', t)

def detect(d, ins, gids):
    score = {}
    selop = None
    for o, op, np_, ln in ins:
        ps = params(d, o, np_)
        if np_ == 1:
            t = rec(d, ps[0])
            if t and JP.search(t) and (len(t) >= 10):
                score[op] = score.get(op, 0) + 1
        elif np_ >= 2 and selop is None:
            for q in ps:
                if rec(d, q) in gids:
                    selop = op
                    break
    return (max(score, key=score.get) if score else None, selop)

def file_lines(path, sel, stat):
    d = _ResourcePath(path).read_bytes()
    ins = instrs(d)
    if not ins:
        stat['nocode'] += 1
        return []
    text_op, sel_op = detect(d, ins, sel)
    if text_op is None:
        stat['empty'].append(os.path.basename(path))
        return []
    stat['files'] += 1
    stat['op'][text_op] = stat['op'].get(text_op, 0) + 1
    out, cur = ([], [])
    for o, op, np_, ln in ins:
        if op == text_op:
            ps = params(d, o, np_)
            if not ps:
                raise ValueError('missing required display text parameter at %x' % o)
            t = rec(d, ps[0])
            stat['text'] += 1
            if t is None:
                stat['fail'] += 1
                raise ValueError('invalid required display text record at %x' % o)
            elif t.strip('\u3000 '):
                cur.append(t)
        elif op == CLICK:
            stat['click'] += 1
            if cur:
                out.append(''.join(cur))
                cur = []
        elif op == sel_op:
            ps = params(d, o, np_)
            gid = next((x for x in (rec(d, p) for p in ps) if x in sel), None)
            stat['sel'] += 1
            if gid:
                if cur:
                    out.append(''.join(cur))
                    cur = []
                out.extend(sel[gid])
                stat['selok'] += 1
            else:
                stat['selmiss'] += 1
                raise ValueError('unresolved displayed choice group at %x: %r' % (o, gid))
    if cur:
        out.append(''.join(cur))
    return [clean(x) for x in out if clean(x).strip()]
CHAPS = {'cap': 0, 'oma': 5, 'mini': 1, 'Date_with_': 6}

def scene_key(path):
    p = path.replace('\\', '/')
    b = os.path.basename(p)[:-4]
    seg = p.split('/')
    gm = re.match('^(\\d+)_', seg[-2]) if len(seg) > 1 else None
    grp = int(gm.group(1)) if gm else 99
    if b.startswith('com_prologue'):
        return (0, 0, int(b[-2:]), 0)
    if b.startswith('com_ending'):
        return (1, 99, int(b[-2:]), 0)
    if b == '99CERO':
        return (0, 0, 90, 0)
    if '_mini' in b:
        return (2, grp, int(re.search('mini(\\d+)', b).group(1)), 0)
    if '_cap' in b:
        return (1, grp, int(re.search('cap(\\d+)', b).group(1)), 0)
    m = re.match('^(\\d+)[a-z]+_oma$', b)
    if m:
        return (4, int(m.group(1)), 0, 0)
    if b.startswith('Date_with_'):
        rank = {'SAKAMAKI': 0, 'MUKAMI': 1, 'TSUKINAMI': 2}
        return (3, rank.get(b[10:], 9), 0, 0)
    return (9, grp, 0, 0)

def legacy_main():
    root, out_path, gbin = (sys.argv[1], sys.argv[2], sys.argv[3])
    sel = load_select(gbin, 6720, 104, 64)
    files = []
    for r, _, fs in os.walk(root):
        for f in fs:
            if f.upper().endswith('.DAT'):
                files.append(os.path.join(r, f))
    files.sort(key=scene_key)
    stat = {'files': 0, 'nocode': 0, 'empty': [], 'text': 0, 'fail': 0, 'click': 0, 'sel': 0, 'selok': 0, 'selmiss': 0, 'op': {}}
    lines = []
    for p in files:
        lines.extend(file_lines(p, sel, stat))
    with open(out_path, 'x', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print(f"[i] 剧本 {stat['files']}  选项组 {len(sel)}  行 {len(lines)}")
    print(f"[i] text_op { {hex(k): v for k, v in stat['op'].items()}}")
    print(f"[i] TEXT {stat['text']} 失败 {stat['fail']} CLICK {stat['click']} SELECT {stat['sel']}（命中 {stat['selok']}/未命中 {stat['selmiss']}）")
    print(f"[i] 无正文文件 {len(stat['empty'])}: {stat['empty'][:8]}")
    print(f'[i] -> {out_path}')

def public_main():
    """Explicit-input, exclusive-output entrypoint; never runs at import time."""
    import argparse as _argparse
    import sys as _sys
    from pathlib import Path as _Path
    parser = _argparse.ArgumentParser(description='DIABOLIK LOVERS LUNATIC PARADE' + '：同游戏历史阅读视图适配器')
    parser.add_argument('--source', required=True, type=_Path, help='递归 SCRIPT 目录 + 本作固定布局选择肢 .gbin 表')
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
