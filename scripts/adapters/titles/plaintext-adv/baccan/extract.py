#!/usr/bin/env python3
"""爽海バッカニアーズ! / PSV / plaintext-adv
cmp.psarc 解包根；system/ 与 script/ 的 UTF-16LE 表/脚本
历史阅读视图；详见README，非原生写回输入。"""
from pathlib import Path as _ResourcePath
import os, re, sys, glob, collections
BASE = ''
SYS = ''
SCR = ''

def rd(p):
    d = _ResourcePath(p).read_bytes()
    if d[:2] == b'\xff\xfe':
        return d[2:].decode('utf-16-le', 'strict')
    if d[:3] == b'\xef\xbb\xbf':
        return d[3:].decode('utf-8', 'strict')
    try:
        t = d.decode('utf-8')
        return d.decode('utf-16-le', 'strict') if '\x00' in t else t
    except Exception:
        return d.decode('utf-16-le', 'strict')

def rows(fname):
    return [l for l in rd(os.path.join(SYS, fname)).replace('\r', '').split('\n') if l]
SOFT = set()
LAB = set()

def _fillset(dst, fname, cols):
    for l in rows(fname):
        c = l.split(',')
        for i in cols:
            if i < len(c) and c[i].strip():
                dst.add(c[i].strip())
EXTRA_INSTR = {'洞窟内での足音1', '人の足音4_走り室内1', 'ビンタ1', 'フレデリック自信21', '洞窟内での足音2', 'ビンタ2', '縦揺れ', '横揺れ', '縦横', '移動モード'}
RE_CAPS = re.compile('^[A-Z][A-Z_0-9]*$')
RE_SCRIPT = re.compile('^\\d\\d_[a-z]+_\\d+(_\\d+)?$')
RE_SCRIPT2 = re.compile('^\\d\\d_[a-z]+_(move|set|last|end)$')
RE_NUM = re.compile('^[0-9]+$')
RE_PUNCT = re.compile('[。、！？…「」『』（）]')

def is_soft(l):
    """表现类指令（可被名字探测跳过）。"""
    return l in SOFT

def is_instr(l):
    if not l:
        return True
    if l in LAB:
        return True
    if RE_CAPS.match(l) or RE_SCRIPT.match(l) or RE_SCRIPT2.match(l) or RE_NUM.match(l):
        return True
    return False

def is_speaker_cand(l):
    return len(l) <= 15 and (not RE_PUNCT.search(l)) and ('\\' not in l)

def load_scripts():
    order = [x.strip() for x in rows('scrlst.csv') if x.strip()]
    cache = {}
    for name in order:
        p = os.path.join(SCR, name + '.txt')
        if os.path.exists(p):
            cache[name] = rd(p).replace('\r', '').split('\n')
    return (order, cache)

def lookahead(lines, i):
    """返回 i 之后第一个「非表现类指令」行（只跳过 SOFT 标签；遇结构指令即停）。"""
    j = i + 1
    while j < len(lines) and (not lines[j] or is_soft(lines[j])):
        j += 1
    return lines[j] if j < len(lines) else ''

def mine_names(order, cache):
    """脚本内迭代挖掘「话者名/名札」集合。

    判据：候选短行（无 。、「」『』（） 与 \\）的下一非指令行以「/『/（ 开头，
          或该下一行已经是已知话者名（处理「内部ID + 显示名」双行形态）。
    """
    names = set()
    for _ in range(6):
        changed = False
        for name in order:
            lines = cache[name]
            for i, l in enumerate(lines):
                if l in names or not is_speaker_cand(l) or is_instr(l):
                    continue
                nxt = lookahead(lines, i)
                if nxt[:1] in ('「', '『', '（') or nxt in names:
                    names.add(l)
                    changed = True
        if not changed:
            break
    return names

def extract_script(name, names, cache):
    """返回该脚本的显示文本行列表（丢弃指令行与话者名行）。"""
    lines = cache[name]
    out = []
    for l in lines:
        if not l or is_instr(l) or l in names:
            continue
        out.append(l)
    return out

def clean(t):
    t = re.sub('<dic[0-9]+>', '', t)
    t = t.replace('</dic>', '')
    t = t.replace('\\', '')
    t = t.replace('･', '・')
    return t

def legacy_main(outpath, dump_names=False):
    order, cache = load_scripts()
    names = mine_names(order, cache)
    if dump_names:
        print('mined names (%d):' % len(names))
        for w in sorted(names):
            print('   ', w)
        return
    all_lines = []
    for name in order:
        if name not in cache:
            continue
        for l in extract_script(name, names, cache):
            c = clean(l)
            if c:
                all_lines.append(c)
    dic = []
    for l in rows('dic.csv'):
        c = l.split(',')
        if len(c) >= 7 and c[0].strip():
            head = c[0].strip()
            body = c[6].replace('\\n', '')
            if not body:
                body = c[5].replace('\\n', '')
            dic.append(f'【{head}】{body}')
    with open(outpath, 'x', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(all_lines))
        if dic:
            f.write('\n')
            f.write('\n'.join(dic))
        f.write('\n')
    print(f'scripts={len(order)} textlines={len(all_lines)} dic={len(dic)} -> {outpath}')

def initialize_tables():
    global SOFT, LAB
    _fillset(SOFT, 'image.csv', [0])
    _fillset(SOFT, 'bgm.csv', [0])
    _fillset(SOFT, 'se.csv', [0])
    _fillset(SOFT, 'effect.csv', [0])
    _fillset(SOFT, 'chara.csv', [1, 2, 3])
    _fillset(LAB, 'scrlst.csv', [0])
    _fillset(LAB, 'talk_mode.csv', [0, 1])
    _fillset(LAB, 'talk_text.csv', [0, 1, 2])
    _fillset(LAB, 'personal.csv', [0])
    _fillset(LAB, 'scene_set.csv', [0, 1, 2])
    _fillset(LAB, 'album_set.csv', list(range(0, 8)))
    _fillset(LAB, 'eventcg.csv', list(range(0, 8)))
    SOFT |= EXTRA_INSTR
    LAB |= SOFT | EXTRA_INSTR

def public_main():
    """Explicit-input, exclusive-output entrypoint; never runs at import time."""
    import argparse as _argparse
    import sys as _sys
    from pathlib import Path as _Path
    parser = _argparse.ArgumentParser(description='爽海バッカニアーズ!' + '：同游戏历史阅读视图适配器')
    parser.add_argument('--source', required=True, type=_Path, help='cmp.psarc 解包根；system/ 与 script/ 的 UTF-16LE 表/脚本')
    parser.add_argument('--output', required=True, type=_Path, help='新的 UTF-8 阅读文本；拒绝覆盖和写入源目录')
    args = parser.parse_args()
    source = args.source.resolve(strict=True)
    output = args.output.resolve()
    if output.exists():
        parser.error('输出已存在，请选择新文件')
    if output == source or (source.is_dir() and output.is_relative_to(source)):
        parser.error('输出不能覆盖输入，也不能放在源目录内')
    global BASE, SYS, SCR
    BASE = str(source)
    SYS, SCR = (os.path.join(BASE, 'system'), os.path.join(BASE, 'script'))
    SOFT.clear()
    LAB.clear()
    initialize_tables()
    print('READING VIEW: historical title profile; nonempty output is not proof of full coverage.', file=_sys.stderr)
    output.parent.mkdir(parents=True, exist_ok=True)
    old_argv = _sys.argv
    _sys.argv = [__file__] + [str(source), str(output)]
    try:
        legacy_main(str(output))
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
