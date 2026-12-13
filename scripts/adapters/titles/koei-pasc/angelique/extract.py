#!/usr/bin/env python3
"""アンジェリーク ルトゥール / PSV / koei-pasc
已解包 script 目录；gzip 的 pasc 节点流
阅读视图；不会生成可写回记录。详见本目录 README。"""
from pathlib import Path as _ResourcePath
import gzip, struct, os, glob, sys, re, collections

def a4(x):
    return x + 3 & ~3
HEADER = 32
T_TEXT = {2, 8}
T_PROMPT = {54}
T_OPTION = {56, 60, 63}
T_NARR = {6}
T_VAR = {4, 5, 7}
T_INVIS = {9}
T_COMMENT = {0}
VAR_SUB = {'#GD30': 'アンジェリーク'}
BOX_BREAK = ''
CONTROL_RE = '[%s]' % re.escape(''.join((bytes([135, b]).decode('cp932') for b in (81, 95, 96))))

def parse_nodes(d):
    n = len(d)
    if n < HEADER or not d.startswith(b'pasc'):
        raise ValueError('not a supported pasc stream')
    pos = HEADER
    out = []
    while pos < n:
        if pos + 16 > n:
            raise ValueError('truncated pasc node header')
        t, l, s, x = struct.unpack_from('<4I', d, pos)
        if s < 16 or s % 4 or pos + s > n:
            raise ValueError('invalid pasc node extent')
        hs = s - a4(l)
        st = None
        if l >= 1:
            if hs < 16 or hs % 4 or pos + hs + l > pos + s:
                raise ValueError('invalid pasc string extent')
            end = pos + hs + l - 1
            if d[end] != 0:
                raise ValueError('unterminated pasc string')
            st = d[pos + hs:end].decode('cp932')
        out.append((t, st))
        pos += s
    return out
_SENT_END = '？！…‥～♪」』】）)'

def fix_period(s):
    """把正文里的 0x8140(U+3000) 按语境还原为「。」或删除"""
    if '\u3000' not in s:
        return s
    out = []
    for i, ch in enumerate(s):
        if ch != '\u3000':
            out.append(ch)
            continue
        prev = s[i - 1] if i > 0 else ''
        if prev == '' or prev == '\n' or prev in _SENT_END or (out and out[-1] == '。'):
            continue
        out.append('。')
    return ''.join(out)

def clean_line(s):
    s = fix_period(s)
    s = s.replace('\n', '')
    s = re.sub(CONTROL_RE, '', s)
    s = s.strip('\u3000')
    return s

def split_box(s):
    """按换框控制码拆分为多行 (本作为空 -> 恒一行)"""
    if not BOX_BREAK:
        return [s]
    return re.split('[%s]' % re.escape(BOX_BREAK), s)
T_PROMPT_EXTRA = {58}

def extract_file(path):
    d = gzip.decompress(_ResourcePath(path).read_bytes())
    ns = parse_nodes(d)
    lines = []
    cur = []

    def flush():
        if cur:
            txt = ''.join(cur)
            for part in split_box(txt):
                part = clean_line(part)
                if part.strip() != '':
                    lines.append(part)
            cur.clear()
    for t, st in ns:
        if t in T_VAR:
            if st is not None:
                cur.append(VAR_SUB.get(st, '〔%s〕' % st))
        elif t in T_INVIS:
            continue
        elif t in T_PROMPT or t in T_PROMPT_EXTRA:
            flush()
            if st is not None:
                cur.append(st)
        elif t in T_OPTION:
            flush()
            if st is not None:
                for part in split_box(st):
                    part = clean_line(part)
                    if part.strip() != '':
                        lines.append(part)
        elif t in T_NARR:
            flush()
            if st:
                for part in split_box(st):
                    part = clean_line(part)
                    if part.strip() != '':
                        lines.append(part)
        elif t in T_TEXT:
            cur.append(st or '')
        else:
            flush()
    flush()
    return lines

def legacy_main():
    root = sys.argv[1]
    out = sys.argv[2]
    skip_dirs = {'999'}
    skip_files = {'090/s090_000_000.sc'}
    files = sorted(glob.glob(os.path.join(root, '**', '*.sc'), recursive=True))
    all_lines = []
    for f in files:
        rel = os.path.relpath(f, root).replace('\\', '/')
        d0 = os.path.basename(os.path.dirname(f))
        if d0 in skip_dirs or rel in skip_files:
            continue
        ls = extract_file(f)
        all_lines.extend(ls)
    print('files:', len(files), 'lines:', len(all_lines))
    cnt = collections.Counter()
    for l in all_lines:
        for m in re.findall('\\u3014[^\\u3015]+\\u3015', l):
            cnt[m] += 1
    print('unresolved vars:', cnt.most_common(20))
    if out:
        with open(out, 'x', encoding='utf-8-sig', newline='\n') as fh:
            fh.write('\n'.join(all_lines) + '\n')
        print('wrote', out)
    return all_lines

def public_main():
    """Explicit-input, exclusive-output entrypoint; never runs at import time."""
    import argparse as _argparse
    import sys as _sys
    from pathlib import Path as _Path
    parser = _argparse.ArgumentParser(description='アンジェリーク ルトゥール' + '：同游戏历史阅读视图适配器')
    parser.add_argument('--source', required=True, type=_Path, help='已解包 script 目录；gzip 的 pasc 节点流')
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
