#!/usr/bin/env python3
"""学園K -Wonderful School Days- V Edition / PSV / hunex-scd
本作 Data/DATA.PAK 与 CORE.DAT；ZIP 包裹的 SCD
阅读视图；不会生成可写回记录。详见本目录 README。"""
from pathlib import Path as _ResourcePath
import struct, zlib, sys, os, re, argparse
JP = re.compile('[\u3040-ヿ一-鿿\u3000-〿！-｠ﾞﾟ]')
IDRE = re.compile('^[0-9]{3}_[0-9]{3}_[0-9]{3}$')

def _iter_single_zips(d):
    """DATA.PAK = 串联的单文件 zip；CORE.DAT = 单个 zip。通用顺序扫描。"""
    i, n = (0, len(d))
    while True:
        i = d.find(b'PK\x03\x04', i)
        if i < 0:
            return
        ver, flag, method, mt, md, crc, csz, usz, nl, el = struct.unpack('<HHHHHIIIHH', d[i + 4:i + 30])
        nm = d[i + 30:i + 30 + nl]
        if 0 < nl < 64 and method == 8 and (csz > 0) and all((32 <= c < 127 for c in nm)) and (d[i + 30 + nl + el + csz:i + 30 + nl + el + csz + 4] == b'PK\x01\x02'):
            try:
                yield (nm.decode('latin1'), zlib.decompress(d[i + 30 + nl + el:i + 30 + nl + el + csz], -15))
            except Exception:
                pass
        i += 4

def dat_entries(blob):
    """内层 `DAT ` 归档 -> [(name, bytes)]"""
    if blob[:4] != b'DAT ':
        return []
    cnt = struct.unpack('<I', blob[4:8])[0]
    out = []
    for k in range(cnt):
        o = 8 + k * 40
        if o + 40 > len(blob):
            break
        nm = blob[o:o + 32].split(b'\x00')[0].decode('latin1')
        sz, off = struct.unpack('<II', blob[o + 32:o + 40])
        if off + sz <= len(blob):
            out.append((nm, blob[off:off + sz]))
    return out

def game_files(pak_path, core_path):
    scds = []
    for _, blob in _iter_single_zips(_ResourcePath(pak_path).read_bytes()):
        for iname, sub in dat_entries(blob):
            if iname.endswith('.SCD'):
                scds.append((iname, sub))
    scds.sort(key=lambda t: t[0])
    core = {}
    for _, blob in _iter_single_zips(_ResourcePath(core_path).read_bytes()):
        for nm, sub in dat_entries(blob):
            core.setdefault(nm, sub)
    return (scds, core)

def parse_choices(blob):
    """CHOICE.BIN -> {(scene_id, idx): [option, ...]}"""
    out = {}
    n = struct.unpack('<I', blob[:4])[0]
    pos = 4
    for _ in range(n):
        if pos + 20 > len(blob):
            break
        size, sid, idx, nopt, _m1 = struct.unpack('<IIIIi', blob[pos:pos + 20])
        p, end, opts = (pos + 20, min(pos + max(size, 20), len(blob)), [])
        while p + 4 <= end and len(opts) < nopt:
            L = struct.unpack('<I', blob[p:p + 4])[0]
            if not 0 < L <= 4000 or p + 4 + L > end:
                p += 4
                continue
            try:
                opts.append(blob[p + 4:p + 4 + L].decode('utf-8').rstrip('\x00'))
            except UnicodeDecodeError:
                p += 4
                continue
            p += 4 + L
            while p % 4:
                p += 1
        out[sid, idx] = opts
        if size < 20:
            break
        pos += size
    return out

def parse_dict(blob):
    """DICT.BIN -> [(title, body)]，正文按行槽拼接"""
    n = struct.unpack('<I', blob[:4])[0]
    pos, out = (4, [])
    for _ in range(n):
        if pos + 16 > len(blob):
            break
        size, idx, _z, tl = struct.unpack('<IIII', blob[pos:pos + 16])
        p = pos + 16
        title = blob[p:p + tl].rstrip(b'\x00').decode('utf-8', 'strict')
        p += tl
        nl = struct.unpack('<I', blob[p:p + 4])[0]
        p += 4
        parts = []
        for _l in range(nl):
            L = struct.unpack('<I', blob[p:p + 4])[0]
            p += 4
            parts.append(blob[p:p + L].rstrip(b'\x00').decode('utf-8', 'strict'))
            p += L
        out.append((title, ''.join(parts)))
        if size < 16:
            break
        pos += size
    return out

def scan_strings(b, minlen=2, maxlen=6000):
    """<u16 len><utf8> 记录 -> [(start, text)]，顺序、不重叠"""
    res, i, n = ([], 0, len(b))
    while i + 4 < n:
        L = b[i] | b[i + 1] << 8
        if minlen <= L <= maxlen and i + 2 + L <= n:
            try:
                s = b[i + 2:i + 2 + L].decode('utf-8')
            except UnicodeDecodeError:
                i += 1
                continue
            s = s.rstrip('\x00')
            if s and (not any((ord(c) < 32 and c not in '\n\t' for c in s))):
                res.append((i, s))
                i += 2 + L
                while i < n and b[i] == 0:
                    i += 1
                continue
        i += 1
    return res

def scan_choices(b):
    """61 00 14 00 <u32 scene_id> <u32 idx> -> [(offset, scene_id, idx)]"""
    res, i, n = ([], 0, len(b))
    while i + 24 <= n:
        if b[i] == 97 and b[i + 1] == 0 and (b[i + 2] == 20) and (b[i + 3] == 0):
            sid, idx = struct.unpack('<II', b[i + 4:i + 12])
            res.append((i, sid, idx))
            i += 24
            continue
        i += 1
    return res

def scd_items(blob, choices):
    """按偏移合并正文 / 选项 / 名札 -> [(kind, text)]，kind ∈ text|opt|name"""
    ev = [('text', o, s) for o, s in scan_strings(blob)]
    for o, sid, idx in scan_choices(blob):
        if (sid, idx) in choices:
            ev.append(('opt', o, list(choices[sid, idx])))
    ev.sort(key=lambda t: t[1])
    items, prev_id = ([], False)
    for kind, _o, payload in ev:
        if kind == 'opt':
            items.append(('opt', payload))
            prev_id = False
            continue
        if IDRE.match(payload):
            prev_id = True
            continue
        if not JP.search(payload):
            prev_id = False
            continue
        if prev_id and len(payload) <= 12:
            prev_id = False
            continue
        items.append(('text', payload))
        prev_id = False
    return items

def clean(s, fam, giv):
    s = s.replace('%&', fam + giv)
    s = s.replace('%', fam)
    s = s.replace('&', giv)
    s = s.replace('$', '')
    s = s.replace('\\', '')
    return s

def legacy_main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pak', default='')
    ap.add_argument('--core', default='')
    ap.add_argument('--out', default='')
    ap.add_argument('--family', default='木野花')
    ap.add_argument('--given', default='沙耶')
    ap.add_argument('--no-dict', action='store_true')
    args = ap.parse_args()
    scds, core = game_files(args.pak, args.core)
    choices = parse_choices(core['CHOICE.BIN']) if 'CHOICE.BIN' in core else {}
    print(f'SCD={len(scds)}  選択肢ブロック={len(choices)}', file=sys.stderr)
    per_file, matched, n_opt = ({}, set(), 0)
    for iname, blob in scds:
        ls = []
        for kind, txt in scd_items(blob, choices):
            if kind == 'opt':
                for o in txt:
                    ls.append(clean(o, args.family, args.given))
                    n_opt += 1
            else:
                ls.append(clean(txt, args.family, args.given))
        per_file[iname] = ls
        for _o, sid, idx in scan_choices(blob):
            matched.add((sid, idx))
    unmatched = [k for k in choices if k not in matched]
    placed = []
    for sid, idx in unmatched:
        fname = str(sid).zfill(7) + '.SCD'
        if fname in per_file:
            for o in choices[sid, idx]:
                per_file[fname].append(clean(o, args.family, args.given))
                n_opt += 1
            placed.append((sid, idx))
    lines = []
    for iname, _blob in scds:
        lines.extend(per_file[iname])
    lines = [l for l in lines if l != '']
    n_text = len(lines) - n_opt
    if not args.no_dict and 'DICT.BIN' in core:
        for title, body in parse_dict(core['DICT.BIN']):
            lines.append(f'【{clean(title, args.family, args.given)}】{clean(body, args.family, args.given)}')
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, 'x', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print(f'正文行={n_text}  选项行={n_opt}  合计={len(lines)}', file=sys.stderr)
    print(f'选项块 内联命中 {len(matched)}/{len(choices)}; 置场景末 {len(placed)}; 仍未定位 {[k for k in unmatched if k not in placed]}', file=sys.stderr)
    print('wrote', args.out, file=sys.stderr)

def public_main():
    """Explicit-input, exclusive-output entrypoint; never runs at import time."""
    import argparse as _argparse
    import sys as _sys
    from pathlib import Path as _Path
    parser = _argparse.ArgumentParser(description='学園K -Wonderful School Days- V Edition' + '：同游戏历史阅读视图适配器')
    parser.add_argument('--source', required=True, type=_Path, help='本作 Data/DATA.PAK 与 CORE.DAT；ZIP 包裹的 SCD')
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
    _sys.argv = [__file__] + ['--pak', str(source), '--core', str(table), '--out', str(output)]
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
