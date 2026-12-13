"""X-Note v2.0 (Zeiva / Flash SWF6 AS2) 剧本文本提取 —— 单文件全链。

用法:
  python xnote_extract.py <rar|swf> <out.txt>

链路: rar(7z) -> SWF CWS zlib -> tag 扫描 -> 双字体码表 -> DefineText 记录驱动定界
      -> run 合并 / 递进态合并 / 滚动窗口取增量 -> 收弃规则 -> UTF-8 BOM + LF
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, re, sys, json, shutil, struct, subprocess, tempfile, zlib
SEVENZIP_CANDIDATES = [_ptp_config.value('input_1ba38297c9'), _ptp_config.value('input_54f40ab83f'), '7z']

def load_swf(path, workdir):
    if path.lower().endswith(('.rar', '.7z', '.zip')):
        exe = next((p for p in SEVENZIP_CANDIDATES if p == '7z' or os.path.exists(p)), '7z')
        subprocess.run([exe, 'x', '-y', path, '-o' + workdir], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        swf = None
        for root, _, files in os.walk(workdir):
            for f in files:
                if f.lower().endswith('.swf'):
                    swf = os.path.join(root, f)
        if not swf:
            raise SystemExit('未找到 .swf')
    else:
        swf = path
    d = open(swf, 'rb').read()
    magic = d[:3]
    if magic == b'CWS':
        body = zlib.decompress(d[8:])
        assert len(body) == struct.unpack('<I', d[4:8])[0] - 8, 'zlib 长度与 FileLength 不符'
    elif magic == b'FWS':
        body = d[8:]
    else:
        raise SystemExit('非 SWF: %r' % magic)
    return body

def scan_tags(body):
    nbits = body[0] >> 3
    pos = (5 + 4 * nbits + 7) // 8 + 4
    tags = []
    while pos < len(body):
        cl = struct.unpack('<H', body[pos:pos + 2])[0]
        code, ln = (cl >> 6, cl & 63)
        pos += 2
        if ln == 63:
            ln = struct.unpack('<I', body[pos:pos + 4])[0]
            pos += 4
        tags.append((code, pos, ln))
        pos += ln
        if code == 0:
            break
    return tags

def build_fonts(body, tags):
    fonts = {}
    for code, p, ln in tags:
        seg = body[p:p + ln]
        if code == 62:
            fid = struct.unpack('<H', seg[:2])[0]
            nl = seg[2]
            flags = seg[3 + nl]
            st = 5 + nl
            if flags & 16:
                fonts[fid] = [struct.unpack('<H', seg[st + 2 * k:st + 2 * k + 2])[0] for k in range((ln - st) // 2)]
            else:
                fonts[fid] = list(seg[st:])
        elif code == 48:
            fid = struct.unpack('<H', seg[:2])[0]
            nl = seg[4]
            ng = struct.unpack('<H', seg[5 + nl:7 + nl])[0]
            i2 = 7 + nl + ng * (4 if seg[2] & 16 else 2)
            ct = struct.unpack('<H', seg[i2:i2 + 2])[0]
            ci = ct + (5 + nl + 2)
            fonts[fid] = [struct.unpack('<H', seg[ci + 2 * k:ci + 2 * k + 2])[0] for k in range(ng)]
    return fonts

class BR:

    def __init__(s, b, bit=0):
        s.b, s.bit = (b, bit)

    def get(s, n):
        if n == 0:
            return 0
        if s.bit + n > len(s.b) * 8:
            raise IndexError
        v = 0
        for _ in range(n):
            v = v << 1 | s.b[s.bit >> 3] >> 7 - (s.bit & 7) & 1
            s.bit += 1
        return v

    def align(s):
        s.bit = s.bit + 7 & ~7

    def byte(s):
        s.align()
        if s.bit + 8 > len(s.b) * 8:
            raise IndexError
        v = s.b[s.bit >> 3]
        s.bit += 8
        return v

    def u16(s):
        s.align()
        if s.bit + 16 > len(s.b) * 8:
            raise IndexError
        v = struct.unpack('<H', s.b[s.bit >> 3:(s.bit >> 3) + 2])[0]
        s.bit += 16
        return v

    def skip(s, n):
        s.align()
        s.bit += 8 * n

def decode_text(seg, fonts, j):
    gb, ab = (seg[j], seg[j + 1])
    if not (1 <= gb <= 16 and 1 <= ab <= 16):
        return None
    br = BR(seg, (j + 2) * 8)
    fid = None
    runs = []
    first = True
    try:
        while br.bit // 8 < len(seg):
            fl = br.byte()
            if fl == 0:
                return runs if runs and all((b == 0 for b in seg[br.bit // 8:])) else None
            if fl & 112:
                return None
            if first and (not fl & 8):
                return None
            first = False
            if fl & 8:
                fid = br.u16()
            if fl & 4:
                br.skip(3)
            if fl & 1:
                br.skip(2)
            if fl & 2:
                br.skip(2)
            if fl & 8:
                br.skip(2)
            n = br.byte()
            if n == 0:
                return None
            cs = fonts.get(fid)
            if not cs:
                return None
            s = ''
            for _ in range(n):
                g = br.get(gb)
                br.get(ab)
                if g >= len(cs):
                    return None
                s += chr(cs[g])
            runs.append(s)
    except IndexError:
        return None

def join_runs(runs):
    out = ''
    for r in runs:
        if not out:
            out = r
            continue
        a, b = (out[-1], r[0])
        if (a.isalnum() or a in '.!?"\')]') and (b.isalnum() or b in '"\''):
            out += ' ' + r
        else:
            out += r
    return out

def extract_items(body, tags):
    fonts = build_fonts(body, tags)
    items = []
    for idx, (code, p, ln) in enumerate(tags):
        if code != 11:
            continue
        seg = body[p:p + ln]
        cands = []
        for j in range(10, 20):
            if j + 2 >= ln:
                break
            r = decode_text(seg, fonts, j)
            if r:
                cands.append(r)
        if len(cands) != 1:
            continue
        cid = struct.unpack('<H', seg[:2])[0]
        items.append({'tag': idx, 'cid': cid, 'text': join_runs(cands[0]), 'runs': len(cands[0])})
    return items
NAME = re.compile("^[A-Za-z?][A-Za-z0-9 ?.'\\-]{0,15}:$")
DROP_EXACT = {'FIN', 'NEXT', 'REPLAY', 'CLOSE', 'BACK', 'RETURN', 'SAVE', 'LOAD', 'HELP', 'NOTE', 'MENU', 'YES', 'NO', 'QUIT', 'RETRY', 'GO!', 'SUCCESS!', 'FAILURE', 'CONTINUE', 'PLAY', 'SFX', 'MORE GAMES', 'ZEIVA INC', 'SAVE GAME', 'LOAD GAME', 'PASSWORD', 'ENTER PASSWORD:', 'TRAIN PSYCHOKINESIS', 'TRAIN CLAIRVOYANCE', 'TRAIN TELEPATHY', 'SUNDAY', 'MONDAY', 'DIRECTED BY MIRAGE', 'ART & STORY BY MIRAGE & NITAROU', '2010 - 2012 © ZEIVA INC PRODUCTION'}
LOC = re.compile('^(CORRIDOR|CLASSROOM|COMPUTER LAB|OFFICE|SCIENCE LAB|LIBRARY|CAFETERIA)$')
SYS = re.compile('^(REPLAY TIPS|ENDING \\d\\d/09|MISCELLANEOUS|DATA \\d\\d$|INSTRUCTION:|Match \\d of the same kinds!|Remember this sequence|Press GO!|What is the correct sequence\\?)')
RANGES = [(322, 533), (1730, 9726)]

def build_lines(items):
    sel = []
    for x in items:
        if not any((a <= x['tag'] <= b for a, b in RANGES)):
            continue
        t = x['text'].strip()
        if not t:
            continue
        if NAME.match(t) or t in DROP_EXACT or LOC.match(t) or SYS.match(t):
            continue
        if re.fullmatch('\\d+', t) or re.fullmatch('[A-Z]', t):
            continue
        sel.append(t)

    def overlap(a, b):
        for k in range(min(len(a), len(b)), 19, -1):
            if a[-k:] == b[:k]:
                return k
        return 0
    out, prev = ([], None)
    for t in sel:
        if prev is not None:
            if t == prev:
                continue
            if t.startswith(prev):
                if out and out[-1] == prev:
                    out[-1] = t
                else:
                    out.append(t)
                prev = t
                continue
            k = overlap(prev, t)
            if k:
                d = t[k:].strip()
                prev = t
                if d:
                    out.append(d)
                continue
        out.append(t)
        prev = t
    pat = re.compile('(?:^|(?<= ))[A-Z][A-Z0-9_\\-]{1,12}:')

    def is_chat(t):
        return t.count('is online ---') >= 1 or len(pat.findall(t)) >= 2

    def split_msgs(t):
        pos = [m.start() for m in pat.finditer(t)]
        if not pos or pos[0] != 0:
            pos = [0] + pos
        return [t[a:b].strip() for a, b in zip(pos, pos[1:] + [len(t)]) if t[a:b].strip()]
    final, seen = ([], set())
    for l in out:
        if is_chat(l):
            for m in split_msgs(l):
                if m not in seen:
                    final.append(m)
                    seen.add(m)
        else:
            final.append(l)
            seen.add(l)
    return final

def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    src, dst = (sys.argv[1], sys.argv[2])
    work = tempfile.mkdtemp(prefix='xnote_')
    try:
        body = load_swf(src, work)
        tags = scan_tags(body)
        items = extract_items(body, tags)
        lines = build_lines(items)
        data = ('\ufeff' + '\n'.join(lines) + '\n').encode('utf-8')
        open(dst, 'wb').write(data)
        print('define_text=%d  decoded=%d  lines=%d  bytes=%d' % (sum((1 for t in tags if t[0] == 11)), len(items), len(lines), len(data)))
    finally:
        shutil.rmtree(work, ignore_errors=True)
if __name__ == '__main__':
    main()
