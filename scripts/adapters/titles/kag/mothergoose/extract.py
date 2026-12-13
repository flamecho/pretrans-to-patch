#!/usr/bin/env python3
"""マザーグースの秘密の館 / PSP / kag
SCRIPT.cpk 已解包的 CP932 .ks 目录
历史阅读视图；详见README，非原生写回输入。"""
from pathlib import Path as _ResourcePath
import os
import re
import sys
BLOCK = re.compile('\\[message([^\\]]*)\\](.*?)\\[/message\\]', re.S)
TAG = re.compile('\\[f(?:\\s[^\\]]*)?\\]|\\[/f\\]')
SKIP = {'test.ks'}

def extract(path, hero):
    raw = _ResourcePath(path).read_bytes()
    d = raw.decode('cp932', 'strict')
    out = []
    for m in BLOCK.finditer(d):
        body = m.group(2)
        parts = [ln.strip() for ln in body.replace('\r', '\n').split('\n')]
        parts = [p for p in parts if p]
        t = ''.join(parts)
        t = TAG.sub('', t).replace('[firstname]', hero).strip()
        if t:
            out.append(t)
    return out

def legacy_main():
    src, dst = (sys.argv[1], sys.argv[2])
    hero = sys.argv[3]
    out, nf = ([], 0)
    for n in sorted(os.listdir(src)):
        if not n.endswith('.ks') or n in SKIP:
            continue
        ls = extract(os.path.join(src, n), hero)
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
    parser = _argparse.ArgumentParser(description='マザーグースの秘密の館' + '：同游戏历史阅读视图适配器')
    parser.add_argument('--source', required=True, type=_Path, help='SCRIPT.cpk 已解包的 CP932 .ks 目录')
    parser.add_argument('--output', required=True, type=_Path, help='新的 UTF-8 阅读文本；拒绝覆盖和写入源目录')
    parser.add_argument('--name', required=True, help='阅读视图主人公默认名')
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
    _sys.argv = [__file__] + [str(source), str(output), args.name]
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
