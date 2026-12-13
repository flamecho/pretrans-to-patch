#!/usr/bin/env python3
"""幕末Rock 超魂 / PSV / hunex-mz
INST.CPK 已解包根；可提供 NOINST.CPK 的 systemdata 幕间目录
阅读视图；不会生成可写回记录。详见本目录 README。"""
from pathlib import Path as _ResourcePath
import os
import re
import sys
import glob
import struct
STR_TAGS = {3, 64259}
PUA_MAP = {'\ue000': '！', '\ue001': '？', '\ue0b1': '・', '\ue0af': '・', '\ue0ae': '！', '\ue0b7': '？'}
FNT = re.compile('\\\\fnt\\d')
JP = re.compile('[ぁ-んァ-ヶー一-龯]')

def walk(d, start=4):
    pos, n, cmds = (start, len(d), [])
    while pos + 4 <= n:
        op, a = struct.unpack_from('<HH', d, pos)
        end = pos + max(a, 1) * 4
        if end > n:
            break
        cmds.append((pos, op, a, end))
        pos = end
    return cmds

def strings_of(d, pos, end):
    out, p = ([], pos)
    while p + 4 <= end:
        w = struct.unpack_from('<I', d, p)[0]
        lo, hi = (w & 65535, w >> 16 & 65535)
        if 1 <= hi <= 1024 and lo in STR_TAGS and (p + 4 + hi * 4 <= end):
            blob = d[p + 4:p + 4 + hi * 4].rstrip(b'\x00')
            try:
                s = blob.decode('cp932')
            except Exception:
                s = None
            if s is not None:
                out.append(s)
                p += 4 + hi * 4
                continue
        p += 4
    return out

def clean(s, drop_pua=False):
    s = FNT.sub('', s)
    for k, v in PUA_MAP.items():
        s = s.replace(k, v)
    if drop_pua:
        s = ''.join((c for c in s if not 57344 <= ord(c) <= 63743))
    s = s.replace('\\n', '').replace('\n', '').replace('\r', '')
    return s.strip()

def skit_strings(d, start=48):
    """SKTH 容器：槽 = [u32 字段] + cp932 文本（NUL 填充）。按 NUL 自定界顺序扫描。"""
    n = len(d)
    out = []
    i = start
    while i < n:
        b = d[i]
        if 129 <= b <= 252:
            j = i
            while j < n and d[j] != 0:
                b1 = d[j]
                if 129 <= b1 <= 159 or 224 <= b1 <= 252:
                    if j + 1 < n and 64 <= d[j + 1] <= 252 and (d[j + 1] != 127):
                        j += 2
                    else:
                        break
                elif b1 in (10, 13) or 32 <= b1 < 127:
                    j += 1
                else:
                    break
            if j < n and d[j] == 0 and (j - i >= 2):
                try:
                    s = d[i:j].decode('cp932')
                except Exception:
                    s = None
                if s:
                    out.append(s)
                    i = j
                    continue
        i += 1
    return out
SKIT_WIN = 4
_OPEN = [('（', '）'), ('「', '」'), ('『', '』'), ('《', '》'), ('【', '】')]

def _unclosed(s):
    """行尾存在未闭合的成对符号 ⇒ 该行是「同一文本框的续行」。"""
    for a, b in _OPEN:
        if s.count(a) > s.count(b):
            return True
    return False

def _stray_closer(s):
    """出现多于开括号的闭括号 ⇒ 该行是「被截断的括号句片段」。"""
    for a, b in _OPEN:
        if s.count(b) > s.count(a):
            return True
    return False

def _fix_parens(lines):
    """收尾清理：删掉开括号已在别处出现过的孤立闭括号片段；否则并回上一行。"""
    out = []
    for i, t in enumerate(lines):
        if _stray_closer(t):
            key = t
            for a, b in _OPEN:
                key = key.replace(a, '').replace(b, '')
            key = key.strip()
            win = lines[:i] + lines[i + 1:]
            if key and any((key in w for w in win)):
                continue
            if out and _unclosed(out[-1]):
                out[-1] += t
                continue
        out.append(t)
    return out

def extract_skits(sysdir):
    """读 ui_skit_00/01/02.skt，返回清洗后的行序列。"""
    files = sorted(glob.glob(os.path.join(sysdir, 'ui_skit_*.skt')))
    lines = []
    for f in files:
        d = _ResourcePath(f).read_bytes()
        seq = []
        for s in skit_strings(d):
            t = clean(s)
            if not t:
                continue
            if t.endswith('\u3000'):
                continue
            if not (JP.search(t) or (len(t) <= 8 and all((c in '…‥・！？、。「」『』（）ー～♪' for c in t)))):
                continue
            if seq and _unclosed(seq[-1]) and (len(seq[-1]) < 60):
                seq[-1] += t
            else:
                seq.append(t)
        for t in seq:
            if t in lines[-SKIT_WIN:]:
                continue
            lines.append(t)
    return _fix_parens(lines)

def legacy_main():
    root, out = (sys.argv[1], sys.argv[2])
    scene = [f for f in glob.glob(os.path.join(root, 'scene', 'script', '*.bin')) if not os.path.basename(f).startswith('staffroll')]
    play = [f for f in glob.glob(os.path.join(root, 'play', 'script', '*.bin')) if os.path.basename(f) != 'test_cutin2.bin']
    items = []
    pua_play_drop = 0
    for fi, f in enumerate(sorted(scene)):
        d = _ResourcePath(f).read_bytes()
        cur = -1
        seq = 0
        for pos, op, a, e in walk(d):
            if op == 98 and e >= pos + 8:
                mid = struct.unpack_from('<I', d, pos + 4)[0]
                cur = mid
                for s in strings_of(d, pos + 4, e):
                    t = clean(s)
                    if t:
                        items.append((mid, seq, t))
                        seq += 1
            elif op == 81:
                for s in strings_of(d, pos + 4, e):
                    t = clean(s)
                    if t:
                        items.append((cur, seq, t))
                        seq += 1
    items.sort(key=lambda x: (x[0], x[1]))
    text_lines, seen = ([], set())
    for mid, sq, t in items:
        k = (mid, t)
        if k in seen:
            continue
        seen.add(k)
        if text_lines and text_lines[-1] == t:
            continue
        text_lines.append(t)
    scene_n = len(text_lines)
    play_lines = []
    play.sort(key=lambda x: [int(k) for k in re.findall('\\d+', os.path.basename(x))] or [0])
    for f in play:
        d = _ResourcePath(f).read_bytes()
        for pos, op, a, e in walk(d):
            if op != 44 or not e:
                continue
            for s in strings_of(d, pos + 4, e):
                t = clean(s, drop_pua=True)
                if not t:
                    pua_play_drop += 1
                    continue
                if not JP.search(t):
                    continue
                if play_lines and play_lines[-1] == t:
                    continue
                play_lines.append(t)
    skit_lines = []
    skit_dir = sys.argv[3] if len(sys.argv) > 3 else None
    if skit_dir and os.path.isdir(skit_dir):
        skit_lines = extract_skits(skit_dir)
    all_lines = text_lines + play_lines + skit_lines
    final = []
    for t in all_lines:
        t = t.replace('\r', '').replace('\x00', '').strip()
        if not t:
            continue
        if final and final[-1] == t:
            continue
        final.append(t)
    with open(out, 'x', encoding='utf-8-sig', newline='\n') as o:
        o.write('\n'.join(final) + '\n')
    print('scene files=%d  play files=%d' % (len(scene), len(play)))
    print('正文+选项=%d  ライブ歌詞=%d  幕間劇=%d  合计=%d' % (scene_n, len(play_lines), len(skit_lines), len(final)))
    print('play 丢弃的纯标记串=%d' % pua_play_drop)

def public_main():
    """Explicit-input, exclusive-output entrypoint; never runs at import time."""
    import argparse as _argparse
    import sys as _sys
    from pathlib import Path as _Path
    parser = _argparse.ArgumentParser(description='幕末Rock 超魂' + '：同游戏历史阅读视图适配器')
    parser.add_argument('--source', required=True, type=_Path, help='INST.CPK 已解包根；可提供 NOINST.CPK 的 systemdata 幕间目录')
    parser.add_argument('--output', required=True, type=_Path, help='新的 UTF-8 阅读文本；拒绝覆盖和写入源目录')
    parser.add_argument('--skit', type=_Path, help='可选的幕间 systemdata 目录')
    args = parser.parse_args()
    source = args.source.resolve(strict=True)
    output = args.output.resolve()
    if output.exists():
        parser.error('输出已存在，请选择新文件')
    if output == source or (source.is_dir() and output.is_relative_to(source)):
        parser.error('输出不能覆盖输入，也不能放在源目录内')
    skit = args.skit.resolve(strict=True) if args.skit else None
    if skit and (output == skit or (skit.is_dir() and output.is_relative_to(skit))):
        parser.error('输出不能覆盖幕间资源')
    print('READING VIEW: historical title profile; nonempty output is not proof of full coverage.', file=_sys.stderr)
    output.parent.mkdir(parents=True, exist_ok=True)
    old_argv = _sys.argv
    _sys.argv = [__file__] + [str(source), str(output)] + ([str(skit)] if skit else [])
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
