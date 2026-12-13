#!/usr/bin/env python3
"""DIABOLIK LOVERS GRAND EDITION / NS / stcm2l
已解包脚本目录 + 本作选择肢 BEA 表
阅读视图；不会生成可写回记录。详见本目录 README。"""
from pathlib import Path as _ResourcePath
import os
import re
import sys
import struct
TEXT, WAIT, SPEAK, SELECT = (1210, 1211, 1212, 1433)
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
        out.append((pos, ic, op, argc, size))
        pos += size
    if pos != end:
        raise ValueError('unconsumed STCM2L code bytes')
    return out
PUNCT_MAP = str.maketrans({'ゝ': '!!', 'ゞ': '!?'})

def fix_punct(s):
    return None if s is None else s.translate(PUNCT_MAP)

def rec(d, p0):
    n = len(d)
    if not 16 <= p0 <= n - 16:
        return None
    a, b, c, L = struct.unpack_from('<IIII', d, p0)
    if b != L // 4 or c != 1 or L <= 0 or (p0 + 16 + L > n):
        return None
    try:
        return fix_punct(d[p0 + 16:p0 + 16 + L].split(b'\x00')[0].decode('cp932'))
    except UnicodeDecodeError:
        return None

def params(d, o, np_):
    return [struct.unpack_from('<I', d, o + 16 + 12 * k)[0] for k in range(np_)]

def load_select(bea_path):
    import zstandard as zstd
    d = _ResourcePath(bea_path).read_bytes()
    i = d.find(b'(\xb5/\xfd')
    out = zstd.ZstdDecompressor().decompress(d[i:])
    assert out[:4] == b'BIN_', out[:8]
    idx_off = struct.unpack_from('<I', out, 20)[0]
    str_off = struct.unpack_from('<I', out, 24)[0]
    cnt = (str_off - idx_off) // 4
    idx = [struct.unpack_from('<I', out, idx_off + 4 * k)[0] for k in range(cnt)]

    def s(n):
        o = str_off + idx[n]
        e = out.find(b'\x00', o)
        return out[o:e].decode('cp932')
    keys = [s(n) for n in range(1, 1003)]
    texts = [s(n) for n in range(1003, 2005)]
    m = {}
    for g in range(len(texts) // 2):
        m[keys[2 * g]] = (texts[2 * g], texts[2 * g + 1])
    return m

def clean(t):
    for k, v in NAME.items():
        t = t.replace(k, v)
    return KW.sub('', t)

def file_lines(path, sel):
    d = _ResourcePath(path).read_bytes()
    out = []
    cur = []
    for o, ic, op, np_, ln in instrs(d):
        if op == TEXT:
            t = rec(d, params(d, o, np_)[0])
            if t is None:
                raise ValueError('invalid required display text record at %x' % o)
            if t is not None and t.strip('\u3000 '):
                cur.append(t)
        elif op == SELECT:
            ps = [rec(d, p) for p in params(d, o, np_)]
            gid = next((x for x in ps if x and x != 'select'), None)
            if gid in sel:
                if cur:
                    out.append(''.join(cur))
                    cur = []
                out.extend(sel[gid])
            else:
                raise ValueError('unresolved displayed choice group at %x: %r' % (o, gid))
        elif op == WAIT:
            if cur:
                out.append(''.join(cur))
                cur = []
    if cur:
        out.append(''.join(cur))
    return [clean(x) for x in out if clean(x).strip()]
WORK = {'ve': 0, 'mb': 1}
CHARA = {'aya': 0, 'kan': 1, 'lai': 2, 'shu': 3, 'rei': 4, 'sub': 5, 'ruk': 6, 'kou': 7, 'yum': 8, 'azu': 9}
CHAP = {'Dark': 0, 'Ecstasy': 1, 'Maniac': 2, 'Heaven': 3, 'After': 4, 'ED': 5}

def scene_key(fn):
    b = fn[:-4]
    m = re.match('^(mb|ve)_prologue_(\\d+)$', b)
    if m:
        return (WORK[m.group(1)], -1, 0, 0, 0, int(m.group(2)))
    m = re.match('^(mb|ve)_(sub_)?([a-z]+)_([A-Za-z]+)_(\\d+)', b)
    if m:
        w = WORK[m.group(1)]
        ch = m.group(3)
        return (w, 1, CHARA.get(ch, 99), CHAP.get(m.group(4), 99), 0, int(m.group(5)))
    return (3, 9, 99, 99, 0, 0)

def legacy_main():
    src, out_path, bea = (sys.argv[1], sys.argv[2], sys.argv[3])
    sel = load_select(bea)
    files = sorted((f for f in os.listdir(src) if f.lower().endswith('.dat')), key=scene_key)
    lines = []
    for fn in files:
        lines.extend(file_lines(os.path.join(src, fn), sel))
    with open(out_path, 'x', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print(f'[i] 文件 {len(files)}  选项组 {len(sel)}  行 {len(lines)} -> {out_path}')

def public_main():
    """Explicit-input, exclusive-output entrypoint; never runs at import time."""
    import argparse as _argparse
    import sys as _sys
    from pathlib import Path as _Path
    parser = _argparse.ArgumentParser(description='DIABOLIK LOVERS GRAND EDITION' + '：同游戏历史阅读视图适配器')
    parser.add_argument('--source', required=True, type=_Path, help='已解包脚本目录 + 本作选择肢 BEA 表')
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
