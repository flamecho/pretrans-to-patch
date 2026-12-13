#!/usr/bin/env python3
"""DIABOLIK LOVERS DARK FATE / PSV / stcm2l
本作 SCRIPT 目录 + 选择肢 .gbin 表
阅读视图；不会生成可写回记录。详见本目录 README。"""
from pathlib import Path as _ResourcePath
import os
import re
import struct
import sys
TEXT, WAIT, SPEAK, SELECT, CLEAR = (1210, 1211, 1212, 1433, 1448)
KW = re.compile('#[A-Za-z][A-Za-z0-9_]*\\[[^\\]]*\\]')
NAME = {'#Name[1]': '小森', '#Name[2]': 'ユイ'}
SKIP = {'0-init.DAT', '1-i_back.DAT', '2-i_chara.DAT', '3-i_flag.DAT', '4-i_movie.DAT', '5-i_effect.DAT', '991.DAT', '992.DAT', '993.DAT', '994.DAT', '995.DAT', '996.DAT', '1000_novel_sample.DAT', '1010_test.DAT'}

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
        out.append((pos, ic, op, argc, size))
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

def speaker_id(d, p0):
    """0x4BC 参数指向 [0][1][1][4] ＋ 1 字节角色 ID（0 = 无名札）。"""
    if not 16 <= p0 < len(d) - 16:
        return None
    return d[p0 + 16]

def load_select(gbin_path, base=46336, rows=723, stride=64):
    d = _ResourcePath(gbin_path).read_bytes()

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

def file_lines(path, sel, stat):
    d = _ResourcePath(path).read_bytes()
    out = []
    cur = []
    for o, ic, op, np_, ln in instrs(d):
        if op == TEXT:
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
        elif op == SELECT:
            ps = params(d, o, np_)
            ids = [rec(d, p) for p in ps]
            gid = next((x for x in ids if x and x != 'select'), None)
            stat['sel'] += 1
            if gid in sel:
                if cur:
                    out.append(''.join(cur))
                    cur = []
                out.extend(sel[gid])
                stat['selok'] += 1
            else:
                stat['selmiss'].append(gid)
                raise ValueError('unresolved displayed choice group at %x: %r' % (o, gid))
        elif op == WAIT:
            stat['wait'] += 1
            if cur:
                out.append(''.join(cur))
                cur = []
        elif op == CLEAR:
            stat['clear'] += 1
    if cur:
        out.append(''.join(cur))
    return [clean(x) for x in out if clean(x).strip()]

def scene_key(fn):
    m = re.match('^(\\d+)', fn)
    return (int(m.group(1)) if m else 9999, fn)

def legacy_main():
    src, out_path, gbin = (sys.argv[1], sys.argv[2], sys.argv[3])
    sel = load_select(gbin)
    files = sorted((f for f in os.listdir(src) if f.upper().endswith('.DAT')), key=scene_key)
    stat = {'text': 0, 'fail': 0, 'wait': 0, 'clear': 0, 'sel': 0, 'selok': 0, 'selmiss': []}
    lines = []
    used = 0
    for fn in files:
        if fn in SKIP:
            continue
        got = file_lines(os.path.join(src, fn), sel, stat)
        used += 1
        lines.extend(got)
    with open(out_path, 'x', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print(f'[i] 文件 {used}/{len(files)}  选项组 {len(sel)}  行 {len(lines)}')
    print(f"[i] TEXT {stat['text']}  解析失败 {stat['fail']}  WAIT {stat['wait']}  CLEAR {stat['clear']}  SELECT {stat['sel']}（命中 {stat['selok']}）")
    if stat['selmiss']:
        miss = [x for x in dict.fromkeys(stat['selmiss']) if x]
        print(f'[!] 未命中组 {len(miss)}: {miss[:8]}')
    print(f'[i] -> {out_path}')

def public_main():
    """Explicit-input, exclusive-output entrypoint; never runs at import time."""
    import argparse as _argparse
    import sys as _sys
    from pathlib import Path as _Path
    parser = _argparse.ArgumentParser(description='DIABOLIK LOVERS DARK FATE' + '：同游戏历史阅读视图适配器')
    parser.add_argument('--source', required=True, type=_Path, help='本作 SCRIPT 目录 + 选择肢 .gbin 表')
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
