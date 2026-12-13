#!/usr/bin/env python3
"""Glass Heart Princess for Nintendo Switch / NS / stcm2l
已解包某一版本的 SCRIPT/*.DAT 目录；本篇和PLATINUM应各自调用
历史阅读视图；详见README，非原生写回输入。"""
from pathlib import Path as _ResourcePath
import os
import re
import sys
import glob
import struct
import collections
A4 = lambda n: n + 3 & ~3
REF_TEXT_RATIO = 0.75
REF_NAME_RATIO = 0.1
MIN_GROUP = 3
NAME_LIKE_RATIO = 0.7
NAME_MAXLEN = 16
RE_GALLERY_FILE = re.compile('(?:シーン|バージョン|イベント)を見ますか')
CHOICE_REFS = {63172, 63220, 63232}
BOX_GAP = 8
JP = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff\\uff10-\\uff19\\uff21-\\uff3a\\uff41-\\uff5a]')
RE_NAMEPUNCT = re.compile('[\\u3000-\\u303f\\u300c-\\u300f\\uff08\\uff09()「」『』。、！!…—―・\\s]')

def name_like(t):
    t = t.replace('？', '')
    return len(t) <= NAME_MAXLEN and (not RE_NAMEPUNCT.search(t))
NAME = {1: '姫乃', 2: '京子', 3: '京子'}
RE_STYLE = re.compile('#[A-Za-z][A-Za-z0-9_]*\\[[^\\]]*\\]')
RE_NAME_INLINE = re.compile('#Name\\[(\\d)\\]')
EXCLUDE_EXACT = {'プロローグ・チュートリアルをスキップしますか？', 'チュートリアルをスキップしますか？', 'ＹＥＳ', 'ＮＯ'}
EXCLUDE_LINE = re.compile('^(?:[!！]?【[^】]{1,20}】|[０-９0-9]{1,2}：[０-９0-9]{2}・.*)$')

def scan_nodes(d):
    """返回 [(start, span, k, ref, text), ...]，按文件顺序。

    节点布局（本作实证，4 型）:
      k=1 头 44B : [1][REF][1][size][self][2.0][2.0][0][L/4][1][L][utf8]   ← 正文/话者名
      k=2 头 56B : [1][REF][2][size][p][2.0][2.0][p2][2.0][2.0][0][L/4][1][L][utf8] ← 选项等
      k=4 头 48B : [0][1][KIND][1][size][self][2.0][2.0][0][L/4][1][L][utf8] ← 正文（带容器前缀）
      k=3 头 32B : [0][1][1][4][KIND][0][L/4][1][L][utf8]                    ← 变体台词列表（可多行）
    自指针 self 恒指向 tail 的 `0` 字段。L = align4(byte_len + 1)。
    """
    n = len(d)
    out = []
    for k in (1, 2):
        hdr = 28 + 12 * k
        i = hdr
        while i < n - 8:
            L = struct.unpack_from('<I', d, i)[0]
            if 4 <= L <= 32768 and L % 4 == 0 and (i + 4 + L <= n):
                s = i - hdr
                ok = struct.unpack_from('<I', d, s)[0] == 1 and struct.unpack_from('<I', d, s + 8)[0] == k and (struct.unpack_from('<I', d, s + 16 + 12 * k)[0] == 0) and (struct.unpack_from('<I', d, s + 16 + 12 * k + 4)[0] == L // 4) and (struct.unpack_from('<I', d, s + 16 + 12 * k + 8)[0] == 1) and (struct.unpack_from('<I', d, s + 16)[0] == i - 12)
                if ok:
                    for j in range(k):
                        if struct.unpack_from('<I', d, s + 16 + 12 * j + 4)[0] != 1073741824 or struct.unpack_from('<I', d, s + 16 + 12 * j + 8)[0] != 1073741824:
                            ok = False
                    if k == 2 and struct.unpack_from('<I', d, s + 28)[0] != s + 12 * k + 32 + L:
                        ok = False
                if ok:
                    raw = d[i + 4:i + 4 + L]
                    t = raw.rstrip(b'\x00')
                    try:
                        txt = t.decode('utf-8')
                    except UnicodeDecodeError:
                        txt = None
                    if txt and all((ord(c) >= 32 for c in txt)) and (A4(len(t) + 1) == L):
                        out.append((s, 32 + 12 * k + L, k, struct.unpack_from('<I', d, s + 4)[0], txt))
            i += 4
    i = 32
    while i < n - 8:
        L = struct.unpack_from('<I', d, i)[0]
        if 4 <= L <= 32768 and L % 4 == 0 and (i + 4 + L <= n):
            ok = struct.unpack_from('<I', d, i - 12)[0] == 0 and struct.unpack_from('<I', d, i - 8)[0] == L // 4 and (struct.unpack_from('<I', d, i - 4)[0] == 1) and (struct.unpack_from('<I', d, i - 32)[0] == 0) and (struct.unpack_from('<I', d, i - 28)[0] == 1) and (struct.unpack_from('<I', d, i - 24)[0] == 1) and (struct.unpack_from('<I', d, i - 20)[0] == 4)
            if ok:
                raw = d[i + 4:i + 4 + L]
                t = raw.rstrip(b'\x00')
                try:
                    txt = t.decode('utf-8')
                except UnicodeDecodeError:
                    txt = None
                if txt and len(txt) >= 2 and JP.search(txt) and all((ord(c) >= 32 for c in txt)) and (A4(len(t) + 1) == L):
                    out.append((i - 32, 36 + L, 3, struct.unpack_from('<I', d, i - 16)[0], txt))
        i += 4
    out.sort()
    return out

def classify_global(all_nodes):
    """【跨文件全局分类】把 (k, REF) 组按「假名/汉字含有率」判为 TEXT/NAME/CHOICE/NOISE。

    REF 在本作**跨文件稳定**（个别文件整体 +0x30），故按全库聚合统计最稳：
    小文件里只有 1~2 条正文的 REF 组不会被误判为噪声。
    """
    grp = collections.defaultdict(list)
    for nodes in all_nodes:
        for nd in nodes:
            grp[nd[2], nd[3]].append(nd[4])
    kind = {}
    for key, texts in grp.items():
        k, ref = key
        if k == 2:
            kind[key] = 'CHOICE' if ref in CHOICE_REFS else 'NOISE'
            continue
        if k == 3:
            kind[key] = 'NOISE' if texts[0].startswith('s_') else 'TEXT'
            continue
        jp = sum((1 for t in texts if JP.search(t))) / len(texts)
        nl = sum((1 for t in texts if name_like(t))) / len(texts)
        if jp < REF_NAME_RATIO:
            kind[key] = 'NOISE'
        else:
            kind[key] = 'NAME' if jp < REF_TEXT_RATIO or nl >= NAME_LIKE_RATIO else 'TEXT'
    return kind

def _u32(d, o):
    return struct.unpack_from('<I', d, o)[0]
RE_ASCII = re.compile('^[\\x20-\\x7e]+$')

def bare_records(d, p, starts=()):
    """从 p 起连续消费「裸记录」[0][L/4][1][L][utf8]。

    k=3 列表的续行用这种形态（无完整头）。两条硬约束：
    ① **碰到另一个已扫描节点的起点就停** —— 否则会把下一个 k=3 列表的表头
       `[0][1][1][4][KIND]` 当「4 字节列表项」（实证 KIND 恰为 ASCII 的 `Iv`/`Vv`/`1x`）
       而把下一框整段重读一遍 ⇒ **同一句输出两次**。
    ② 纯 ASCII 的 4 字节项 ⇒ 记 `('break',None)` 断框（A/B 变体分界）。
    返回 (items, next_end)，item ∈ ('text', str) | ('break', None)。
    """
    n = len(d)
    items = []
    while p + 16 <= n and p not in starts:
        if _u32(d, p) != 0 or _u32(d, p + 8) != 1:
            break
        L = _u32(d, p + 12)
        if not (4 <= L <= 32768 and L % 4 == 0 and (_u32(d, p + 4) == L // 4) and (p + 16 + L <= n)):
            break
        t = d[p + 16:p + 16 + L].rstrip(b'\x00')
        try:
            s = t.decode('utf-8')
        except UnicodeDecodeError:
            break
        if not (s and all((ord(c) >= 32 for c in s)) and (A4(len(t) + 1) == L)):
            break
        items.append(('break', None) if RE_ASCII.match(s) else ('text', s))
        p += 16 + L
    return (items, p)

def build_boxes(d, nodes, kind):
    """把正文/话者名/选项节点按「地址连续 + 话者名断框」分组为文本框。"""
    msgs = [nd for nd in nodes if kind[nd[2], nd[3]] in ('TEXT', 'NAME', 'CHOICE')]
    msgs.sort(key=lambda x: x[0])
    all_starts = {nd[0] for nd in nodes}
    boxes = []
    cur = None
    prev_end = None
    for s, span, k, ref, txt in msgs:
        kd = kind[k, ref]
        new = (kd in ('NAME', 'CHOICE') or k == 3) or cur is None or (not 0 <= s - prev_end <= BOX_GAP)
        if new:
            if cur:
                boxes.append(cur)
            cur = {'name': None, 'lines': []}
        if kd == 'NAME':
            cur['name'] = txt
        else:
            cur['lines'].append(txt)
        tail, p = bare_records(d, s + span, all_starts)
        for kind2, tx in tail:
            if kind2 == 'break':
                if cur and cur['lines']:
                    boxes.append(cur)
                cur = {'name': None, 'lines': []}
            else:
                cur['lines'].append(tx)
        if kd == 'CHOICE':
            if cur and cur['lines']:
                boxes.append(cur)
            cur = None
        prev_end = p
    if cur:
        boxes.append(cur)
    return boxes

def transform(txt):
    txt = RE_NAME_INLINE.sub(lambda m: NAME.get(int(m.group(1)), m.group(0)), txt)
    txt = RE_STYLE.sub('', txt)
    return txt

def process_file(path, kind):
    d = _ResourcePath(path).read_bytes()
    nodes = scan_nodes(d)
    boxes = build_boxes(d, nodes, kind)
    lines = []
    for b in boxes:
        if not b['lines']:
            continue
        s = transform(''.join(b['lines'])).strip()
        if not s or s in EXCLUDE_EXACT or EXCLUDE_LINE.match(s):
            continue
        if not JP.search(s) and (not re.search('[「」『』。、！？…—]', s)):
            continue
        lines.append(s)
    return (lines, nodes)

def legacy_main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 1
    srcs = sys.argv[1].split(',')
    out = sys.argv[2]
    files = []
    for src in srcs:
        files.extend(sorted(glob.glob(os.path.join(src, '*.DAT'))))
    per_file = []
    for f in files:
        per_file.append((f, scan_nodes(_ResourcePath(f).read_bytes())))
    kind = classify_global([ns for _, ns in per_file])
    all_lines = []
    skipped = []
    for f, nodes in per_file:
        if any((kind[nd[2], nd[3]] == 'TEXT' and RE_GALLERY_FILE.search(nd[4]) for nd in nodes)):
            skipped.append(os.path.basename(f))
            continue
        lines, _ = process_file(f, kind)
        all_lines.extend(lines)
    if skipped:
        sys.stderr.write('[skip gallery/scene-select] %s\n' % ','.join(skipped))
    with open(out, 'x', encoding='utf-8-sig', newline='\n') as fh:
        for ln in all_lines:
            fh.write(ln + '\n')
    print('files=%d lines=%d -> %s' % (len(files), len(all_lines), out))
    return 0

def public_main():
    """Explicit-input, exclusive-output entrypoint; never runs at import time."""
    import argparse as _argparse
    import sys as _sys
    from pathlib import Path as _Path
    parser = _argparse.ArgumentParser(description='Glass Heart Princess for Nintendo Switch' + '：同游戏历史阅读视图适配器')
    parser.add_argument('--source', required=True, type=_Path, help='已解包某一版本的 SCRIPT/*.DAT 目录；本篇和PLATINUM应各自调用')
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
