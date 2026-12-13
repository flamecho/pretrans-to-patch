#!/usr/bin/env python3
"""Last Convert / PC / nscripter
本作 nscript.dat；固定 XOR84 的 NScripter 文本
历史阅读视图；详见README，非原生写回输入。"""
from pathlib import Path as _ResourcePath
import re
import sys
XOR = 132
CMD = re.compile('^[!A-Za-z_/]')
PLATE_LINE = re.compile('^【([^】]{1,20})】$')
PLATE_HEAD = re.compile('^【[^】]{1,20}】')
INLINE_CODE = re.compile('![a-z]+\\d*|#[0-9A-Fa-f]{6}')

def decode(path):
    return bytes((b ^ XOR for b in _ResourcePath(path).read_bytes())).decode('cp932', 'strict')

def load_lines(text):
    """截取正文段：*game_start .. *define 之前。"""
    lines = text.split('\n')
    out, on = ([], False)
    for l in lines:
        s = l.strip()
        if s.startswith('*game_start'):
            on = True
            continue
        if s.startswith('*define'):
            break
        if on:
            out.append(l)
    return out

def tidy(s):
    s = INLINE_CODE.sub('', s)
    s = s.replace('_', '')
    return s.strip()

def extract(lines):
    frames, opts = ([], [])
    segs, seg = ([], '')
    stats = dict(at=0, bs=0, soft=0, plates=0, plate_inline=0)

    def close_seg():
        nonlocal seg
        t = tidy(seg)
        seg = ''
        if t:
            segs.append(t)

    def close_frame():
        nonlocal segs
        close_seg()
        if segs:
            frames.append(segs)
        segs = []
    i = 0
    while i < len(lines):
        raw = lines[i]
        i += 1
        s = raw.strip()
        if not s:
            continue
        if s.startswith('*'):
            close_frame()
            continue
        if s.startswith(';'):
            continue
        if s == 'select' or s.startswith('select ') or s.startswith('csel'):
            close_frame()
            body = ''
            while i < len(lines):
                body += lines[i].strip()
                i += 1
                if body.rstrip().endswith(','):
                    continue
                break
            for q in re.findall('"([^"]*)"', body):
                if q.startswith('*') or q.startswith(':'):
                    continue
                q = tidy(q.replace('\\', ''))
                if q:
                    opts.append((len(frames), q))
            continue
        if s in ('br', 'textclear'):
            close_frame()
            continue
        if CMD.match(s):
            continue
        m = PLATE_LINE.match(s)
        if m:
            close_seg()
            stats['plates'] += 1
            continue
        m = PLATE_HEAD.match(s)
        if m:
            s = s[m.end():]
            stats['plate_inline'] += 1
            if not s:
                continue
        for piece in re.split('([@\\\\])', s):
            if piece == '@':
                close_seg()
                stats['at'] += 1
                continue
            if piece == '\\':
                close_frame()
                stats['bs'] += 1
                continue
            body = tidy(piece)
            if not body:
                continue
            if CMD.match(body) or body.startswith('"'):
                close_seg()
                continue
            if seg:
                seg += body
                stats['soft'] += 1
            else:
                seg = body
    close_frame()
    return (frames, opts, stats)

def render(frames, opts):
    out = []
    by_pos = {}
    for pos, t in opts:
        by_pos.setdefault(pos, []).append(t)
    for n, segs in enumerate(frames):
        out.extend(by_pos.get(n, []))
        if len(segs) == 1:
            out.append(segs[0])
        else:
            out.extend(segs)
            out.append(''.join(segs))
    out.extend(by_pos.get(len(frames), []))
    return out

def legacy_main():
    src, dst = (sys.argv[1], sys.argv[2])
    frames, opts, st = extract(load_lines(decode(src)))
    lines = [l for l in render(frames, opts) if l.strip()]
    multi = sum((1 for f in frames if len(f) > 1))
    seg_total = sum((len(f) for f in frames))
    print('frames=%d segs=%d multi=%d opts=%d 点击版=%d 页版=%d 对照版=%d A(\\)=%d B(@)=%d soft=%d plates=%d plate_inline=%d' % (len(frames), seg_total, multi, len(opts), seg_total + len(opts), len(frames) + len(opts), len(lines), st['bs'], st['at'], st['soft'], st['plates'], st['plate_inline']))
    with open(dst, 'x', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')

def public_main():
    """Explicit-input, exclusive-output entrypoint; never runs at import time."""
    import argparse as _argparse
    import sys as _sys
    from pathlib import Path as _Path
    parser = _argparse.ArgumentParser(description='Last Convert' + '：同游戏历史阅读视图适配器')
    parser.add_argument('--source', required=True, type=_Path, help='本作 nscript.dat；固定 XOR84 的 NScripter 文本')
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
