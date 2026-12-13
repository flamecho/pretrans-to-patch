#!/usr/bin/env python3
"""いっしょにごはん。 / PSP / stcm2l
UNION.CPK 已解包的纯数字 DAT 文件目录
阅读视图；不会生成可写回记录。详见本目录 README。"""
from pathlib import Path as _ResourcePath
import os
import re
import struct
import sys
JP = re.compile('[ぁ-んァ-ヴー一-龠]')
TAGS = re.compile('#(?:Name|Color|Scale|Pos|Ruby|Kana|Font|Speed|Wait|SE|Flag|Var)\\[[^\\]]*\\]')
SKIP_CMDS = {1, 5, 0, 216, 189, 61}
KANA = re.compile('[ぁ-んァ-ヴ]')
OPT = {231: 3, 230: 3}
SKIP_IDS = {5000, 5001, 5500, 5501}

def ops_of(d):
    if len(d) < 64 or not d.startswith(b'STCM2L'):
        raise ValueError('not supported STCM2L')
    i = d.find(b'CODE_START')
    if i < 64:
        raise ValueError('missing CODE_START')
    end = struct.unpack_from('<I', d, 32)[0]
    off = i + 24
    if not off <= end <= len(d):
        raise ValueError('invalid payload region')
    out = []
    while off < end:
        if off + 4 > end:
            raise ValueError('truncated STCM payload size')
        size = struct.unpack_from('<I', d, off)[0]
        if size < 4 or size % 4 or off + size > end:
            raise ValueError('invalid STCM payload extent at %x' % off)
        out.append(d[off + 4:off + size])
        off += size
    return out

def split(p):
    s = 0
    while len(p) - 12 * (s + 1) >= 12:
        w = struct.unpack_from('<III', p, 12 * s)
        if w[1] == 4278190080 and w[2] == 4278190080:
            s += 1
        else:
            break
    rest = p[12 * s:]
    if len(rest) < 12:
        return (s, [], None)
    if struct.unpack_from('<I', rest, len(rest) - 12)[0] != 0:
        return (s, [], None)
    cmd, flag = struct.unpack_from('<II', rest, len(rest) - 8)
    mid = rest[:-12]
    recs, j = ([], 0)
    while j + 16 <= len(mid):
        a, b, c, L = struct.unpack_from('<IIII', mid, j)
        if a == 0 and b == L // 4 and (c == 1) and (4 <= L <= 20000) and (j + 16 + L <= len(mid)):
            recs.append(mid[j + 16:j + 16 + L].split(b'\x00')[0].decode('cp932', 'strict'))
            j += 16 + L
        else:
            break
    return (s, recs, (cmd, flag) if j == len(mid) else None)

def clean(t, hero1, hero2):
    t = t.replace('#Name[1]', hero1).replace('#Name[2]', hero2)
    t = TAGS.sub('', t)
    return t.replace('\uf8f2', '').replace('\uf8f3', '').strip('\u3000').strip()

def extract(d, h1, h2):
    sp = [split(p) for p in ops_of(d)]
    lines, opts, cur = ([], [], [])
    want = False

    def flush():
        if cur:
            t = ''.join(cur).strip()
            if t:
                lines.append(t)
            del cur[:]

    def flush_opts():
        if opts:
            lines.extend(opts)
            del opts[:]
    for s, recs, t in sp:
        if t is None:
            want = False
            continue
        cmd = t[0]
        if cmd == 212:
            flush()
            flush_opts()
            want = True
            continue
        if want and cmd == 210 and (len(recs) == 1):
            want = False
            continue
        want = False
        if cmd in OPT and s == OPT[cmd] and (len(recs) == 1) or (cmd == 1 and s == 3 and (len(recs) == 1)):
            flush()
            x = clean(recs[0], h1, h2)
            if x:
                opts.append(x)
            continue
        if cmd in SKIP_CMDS or s > 1 or len(recs) != 1:
            continue
        if cmd == 51 and (not KANA.search(recs[0])):
            continue
        x = clean(recs[0], h1, h2)
        if not x or x.isascii():
            continue
        if cmd == 210:
            cur.append(x)
        else:
            cur.append(x)
            flush()
            flush_opts()
    flush()
    flush_opts()
    return lines

def legacy_main():
    src, dst = (sys.argv[1], sys.argv[2])
    h1, h2 = (sys.argv[3], sys.argv[4])
    out, nf = ([], 0)
    for n in sorted(os.listdir(src), key=lambda x: int(x.split('.')[0])):
        d = _ResourcePath(os.path.join(src, n)).read_bytes()
        if d[:5] != b'STCM2':
            continue
        if int(n.split('.')[0]) in SKIP_IDS:
            continue
        ls = extract(d, h1, h2)
        if ls:
            nf += 1
            out.extend(ls)
    with open(dst, 'x', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(out) + '\n')
    print('files', nf, 'lines', len(out), '->', dst)

def public_main():
    """Explicit-input, exclusive-output entrypoint; never runs at import time."""
    import argparse as _argparse
    import sys as _sys
    from pathlib import Path as _Path
    parser = _argparse.ArgumentParser(description='いっしょにごはん。' + '：同游戏历史阅读视图适配器')
    parser.add_argument('--source', required=True, type=_Path, help='UNION.CPK 已解包的纯数字 DAT 文件目录')
    parser.add_argument('--output', required=True, type=_Path, help='新的 UTF-8 阅读文本；拒绝覆盖和写入源目录')
    parser.add_argument('--family', required=True, help='阅读视图默认姓')
    parser.add_argument('--given', required=True, help='阅读视图默认名')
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
    _sys.argv = [__file__] + [str(source), str(output), args.family, args.given]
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
