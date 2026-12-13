#!/usr/bin/env python3
"""水の旋律 / PSP / thfs
本作 GAMEDATA.DAT；THFS + 内联 cp932 脚本
阅读视图；不会生成可写回记录。详见本目录 README。"""
from pathlib import Path as _ResourcePath
import struct, re, sys, os, collections
TXT_CTRL = re.compile('%[A-Za-z](?:[A-Za-z]|[0-9]{0,3})')
JPCHAR = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff]')
HIRA = re.compile('[\\u3041-\\u309f]')
HALFKANA = re.compile('[\\uff66-\\uff9f]')
ASCII2 = re.compile('[A-Za-z0-9]{2,}')
OKSTART = re.compile('^[\\u3005\\u3007\\u3041-\\u309f\\u30a0-\\u30ff\\u4e00-\\u9fff【「『（〈《〔\\[＊☆♪―－〜\\uff10-\\uff19\\uff21-\\uff3a\\uff41-\\uff5a]')
NAME = re.compile('^【[^】]{1,20}】')
EXCLUDE = ('SHORTCUT', 'DATA', 'MAIN', 'DMENU', 'DBG', 'INIT', 'JIS2UCS', 'SYS')

def thfs_entries(path):
    d = _ResourcePath(path).read_bytes()
    if len(d) < 24:
        raise ValueError('truncated THFS header')
    magic, total, count, _ = struct.unpack_from('<4sIII', d, 0)
    if magic != b'THFS' or count > (len(d) - 24) // 64:
        raise ValueError('invalid THFS header/table')
    ents = []
    ranges = []
    for i in range(count):
        o = 24 + i * 64
        nm = d[o:o + 32].split(b'\x00')[0].decode('cp932')
        off, sz, _z, sz3 = struct.unpack_from('<IIII', d, o + 40)
        if not nm or off < 24 + count * 64 or off + sz > len(d):
            raise ValueError('THFS payload outside archive')
        if nm in {x[0] for x in ents}:
            raise ValueError('duplicate THFS name')
        ents.append((nm, off, sz))
        if sz:
            ranges.append((off, off + sz))
    for before, after in zip(sorted(ranges), sorted(ranges)[1:]):
        if before[1] > after[0]:
            raise ValueError('overlapping THFS payloads')
    return (d, ents)

def dec_ok(seg):
    """cp932 完整性检查（不含 NUL / 控制字节 / 半角假名之外的可疑字节）"""
    i, n = (0, len(seg))
    while i < n:
        c = seg[i]
        if c < 32 or c == 127:
            return False
        if 129 <= c <= 159 or 224 <= c <= 252:
            if i + 1 >= n:
                return False
            s = seg[i + 1]
            if not (64 <= s <= 126 or 128 <= s <= 252):
                return False
            i += 2
        elif c < 128 or 161 <= c <= 223:
            i += 1
        else:
            return False
    return True

def natkey(s):
    return [int(t) if t.isdigit() else t for t in re.split('(\\d+)', s)]

def clean(t):
    t = TXT_CTRL.sub('', t)
    t = t.replace('\r', '').replace('\n', '')
    t = NAME.sub('', t)
    return t.strip(' \u3000')

def core_of(s):
    """剥掉开头的连续控制码（%S020%LC%FS...），返回正文部分"""
    m = re.match('^(?:%[A-Za-z](?:[A-Za-z]|[0-9]{0,3}))+', s)
    return s[m.end():] if m else s

def is_ctrl_only(s):
    return re.fullmatch('(?:%[A-Za-z](?:[A-Za-z]|[0-9]{0,3}))+', s) is not None

def is_text_seg(s, opt=False, loose=False):
    """正文段判定（s 已剥前导控制码）
    loose=True：自带页尾(%P/%p)或特效尾(%O)⇒ 本身就是「上屏」信号，放宽
    opt=True  ：选项区，允许短句 / 无平假名的地名"""
    if not s or not JPCHAR.search(s):
        return False
    if HALFKANA.search(s):
        return False
    if s[0].isascii():
        return False
    if ASCII2.search(s) and (not HIRA.search(s)):
        return False
    if opt or loose:
        return True
    if HIRA.search(s):
        return True
    return len(s) >= 2 and bool(re.search('[…‥「」『』、。！？・]', s))

def extract_file(b):
    """返回 [(kind, text)]，kind: body / option / effect"""
    out = []
    pending = []
    opt_mode = False

    def flush(kind):
        nonlocal pending
        if pending:
            txt = ''.join((clean(x) for x in pending))
            pending = []
            if txt:
                out.append((kind, txt))
    segs = []
    st = 0
    for i, c in enumerate(b):
        if c == 0:
            segs.append(b[st:i])
            st = i + 1
    for seg in segs:
        if not seg:
            continue
        try:
            s = seg.decode('cp932')
        except UnicodeDecodeError:
            s = None
        if s is None or not dec_ok(seg):
            flush('option' if opt_mode else 'body')
            opt_mode = False
            continue
        core = core_of(s)
        if not core:
            if ('%P' in s or '%p' in s) and pending:
                flush('option' if opt_mode else 'body')
            if '%p' in s:
                opt_mode = True
            elif '%P' in s:
                opt_mode = False
            continue
        has_p = core.rstrip().endswith(('%P', '%p'))
        eff = re.sub('%O\\d*$', '', core)
        is_eff = eff != core and bool(eff)
        if has_p:
            flush('option' if opt_mode else 'body')
            if is_text_seg(eff if is_eff else core, loose=True):
                txt = clean(s)
                if txt:
                    out.append(('body', txt))
            opt_mode = core.rstrip().endswith('%p')
        elif is_eff:
            flush('option' if opt_mode else 'body')
            if len(eff) >= 4 and re.search('[\\u3041-\\u30ff\\u4e00-\\u9fff]{2,}', eff) and is_text_seg(eff, loose=True):
                txt = clean(s)
                if txt:
                    out.append(('effect', txt))
            opt_mode = False
        elif opt_mode:
            if is_text_seg(core, opt=True):
                txt = clean(s)
                if txt:
                    out.append(('option', txt))
        elif is_text_seg(core):
            pending.append(s)
        else:
            flush('option' if opt_mode else 'body')
            opt_mode = False
    flush('option' if opt_mode else 'body')
    return out

def legacy_main():
    src = sys.argv[1]
    dst = sys.argv[2]
    d, ents = thfs_entries(src)
    files = [(n, o, s) for n, o, s in ents if n.upper().endswith('.BIN') and (not any((n.upper().startswith(e) for e in EXCLUDE)))]
    files.sort(key=lambda x: natkey(x[0]))
    lines = []
    stat = collections.Counter()
    for nm, off, sz in files:
        items = extract_file(d[off:off + sz])
        for kind, t in items:
            stat[kind] += 1
            lines.append(t)
    print('文件 %d / 条目 %d / %s' % (len(files), len(lines), dict(stat)))
    if dst:
        with open(dst, 'x', encoding='utf-8-sig', newline='\n') as f:
            f.write('\n'.join(lines) + '\n')
        print('写出 %s' % dst)

def public_main():
    """Explicit-input, exclusive-output entrypoint; never runs at import time."""
    import argparse as _argparse
    import sys as _sys
    from pathlib import Path as _Path
    parser = _argparse.ArgumentParser(description='水の旋律' + '：同游戏历史阅读视图适配器')
    parser.add_argument('--source', required=True, type=_Path, help='本作 GAMEDATA.DAT；THFS + 内联 cp932 脚本')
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
