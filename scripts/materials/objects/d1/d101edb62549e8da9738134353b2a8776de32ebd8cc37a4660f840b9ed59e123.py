# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""
Lamento -BEYOND THE VOID- (Windows 10 Support Edition)  —  Nitroplus NPA / NSS
全テキスト抽出ツール

チェーン:
  nss.npa / system.npa  (RAR5 ヘッダ暗号, パスワード)
    -> Nitroplus "NPA\\x01" アーカイブ (index 名は key1*key2 で復号 / 中身は DJANGO スキームで復号)
    -> 内部 .nss  (Nitroplus 独自スクリプト = NScripter 派生)
    -> <PRE boxNN> [textNNN] ... </PRE> ブロック = 1 テキストオブジェクト
       ブロック内 <K>/<k>/<Ｋ>/<?> = クリック待ち -> 1 クリック = 1 行
       (ブロック内の改行は同一メッセージ内のソフト改行として結合)

使い方:
  python lamento_extract.py <nss.npa のあるディレクトリ> <出力txt>
"""
import struct, sys, os, zlib, re, glob, json
NPA_SCHEMES = None
BASE_TABLE = bytes([111, 5, 106, 191, 161, 199, 142, 251, 212, 47, 128, 88, 74, 23, 59, 177, 137, 236, 160, 159, 211, 252, 194, 4, 104, 3, 243, 37, 190, 36, 241, 189, 184, 65, 201, 39, 14, 163, 216, 127, 91, 143, 22, 73, 170, 178, 24, 167, 51, 228, 219, 72, 202, 222, 174, 205, 19, 31, 21, 46, 57, 245, 30, 221, 15, 136, 76, 152, 54, 180, 63, 9, 131, 253, 50, 186, 20, 48, 122, 99, 185, 86, 149, 97, 204, 139, 239, 218, 229, 44, 220, 18, 26, 103, 35, 80, 209, 195, 126, 109, 182, 144, 60, 179, 11, 226, 145, 112, 168, 223, 68, 196, 244, 1, 92, 16, 6, 231, 84, 64, 67, 114, 56, 188, 227, 7, 250, 52, 2, 164, 247, 116, 169, 77, 66, 165, 133, 53, 121, 210, 118, 151, 69, 79, 8, 90, 176, 238, 81, 115, 105, 158, 148, 71, 119, 41, 217, 100, 17, 235, 55, 172, 32, 98, 154, 107, 156, 117, 34, 135, 171, 120, 83, 200, 93, 173, 42, 242, 203, 183, 13, 237, 134, 85, 255, 25, 87, 215, 213, 96, 198, 61, 234, 193, 108, 225, 192, 101, 132, 197, 224, 62, 125, 40, 102, 175, 28, 155, 207, 129, 78, 38, 89, 43, 95, 123, 232, 141, 82, 124, 248, 130, 12, 249, 140, 233, 181, 230, 49, 147, 70, 94, 29, 27, 75, 113, 214, 146, 58, 166, 45, 0, 157, 187, 110, 240, 153, 206, 33, 10, 208, 246, 254, 162, 138, 150])
DJANGO = (7, 2271560481, bytes.fromhex('eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee1e4e66b6'))

def gen_table(order, titleid):
    table = bytearray(256)
    for i in range(256):
        edx = i << 4
        dl = edx + order[i & 15] & 255
        dh = edx + (order[i >> 4] << 8) & 65280
        table[BASE_TABLE[i]] = (dh | dl) >> 4 & 255
    for i in range(17, len(order), 2):
        a, b = (order[i - 1], order[i])
        table[a], table[b] = (table[b], table[a])
    if titleid == 22:
        tt = bytearray(256)
        for i in range(256):
            r = table[i]
            r = table[r]
            r = table[r]
            tt[i] = ~r & 255
        table = tt
    return bytes(table)

def npa_decrypt_name(index, curfile, ak):
    key = 252 * index & 4294967295
    for sh in (24, 16, 8, 0):
        key = key - (ak >> sh) & 4294967295
    for sh in (24, 16, 8, 0):
        key = key - (curfile >> sh) & 4294967295
    return key & 255

def npa_extract(npa_path, scheme):
    """NPA -> {name: decompressed_bytes}"""
    d = open(npa_path, 'rb').read()
    assert d[:4] == b'NPA\x01', 'not NPA'
    key1 = struct.unpack_from('<i', d, 7)[0]
    key2 = struct.unpack_from('<i', d, 11)[0]
    compressed = d[15]
    total = struct.unpack_from('<i', d, 17)[0]
    dirsize = struct.unpack_from('<I', d, 37)[0]
    arc_key = key1 * key2 & 4294967295
    titleid, namekey, order = scheme
    tab = gen_table(order, titleid)
    cur = 41
    ents = []
    for i in range(total):
        ns = struct.unpack_from('<i', d, cur)[0]
        raw = bytearray(d[cur + 4:cur + 4 + ns])
        for x in range(ns):
            raw[x] = raw[x] + npa_decrypt_name(x, i, arc_key) & 255
        info = cur + 5 + ns
        fid, off, size, unp = struct.unpack_from('<IIII', d, info)
        ents.append((bytes(raw), dirsize + off + 41, size, unp))
        cur += 4 + ns + 17
    out = {}
    for name, base, size, unp in ents:
        enc_len = 4096 + (0 if titleid == 9 else len(name))
        key = namekey
        for b in name:
            key -= b
        key *= len(name)
        if titleid != 9:
            key = key + arc_key & 4294967295
            key = key * unp & 4294967295
        key &= 255
        n = min(enc_len, size)
        buf = bytearray(d[base:base + n])
        if titleid == 9:
            for i in range(n):
                buf[i] = tab[buf[i]] - key & 255
        else:
            for i in range(n):
                buf[i] = tab[buf[i]] - key - i & 255
        data = bytes(buf) + d[base + n:base + size]
        try:
            data = zlib.decompress(data)
        except Exception:
            pass
        out[name.decode('cp932')] = data
    return out
JP = re.compile('[ぁ-ゖァ-ヺ一-龥\u3040-ゟ]')
CLICK = re.compile('<[KkＫ]>|<\\?>')
RUBY = re.compile('<RUBY\\s+text="[^"]*">(.*?)</RUBY>', re.S)
TAG = re.compile('<[^>]*>')
WS = re.compile('^[\\s\\u3000]+|[\\s\\u3000]+$')

def clean_text(s):
    s = s.replace('\r\n', '\n').replace('\r', '\n')
    s = RUBY.sub('\\1', s)
    s = TAG.sub('', s)
    parts = [WS.sub('', p) for p in s.split('\n')]
    return ''.join((p for p in parts if p))

def split_args(argstr):
    args, buf, q, esc = ([], '', False, False)
    for ch in argstr:
        if esc:
            buf += ch
            esc = False
            continue
        if ch == '\\' and q:
            esc = True
            continue
        if ch == '"':
            q = not q
            buf += ch
            continue
        if ch == ',' and (not q):
            args.append(buf)
            buf = ''
            continue
        buf += ch
    if buf.strip() != '' or args:
        args.append(buf)
    return [a.strip() for a in args]

def str_args(argstr):
    return re.findall('"((?:[^"\\\\]|\\\\.)*)"', argstr)

def find_call(line, name):
    m = re.search(re.escape(name) + '\\s*\\(', line)
    if not m:
        return None
    i = m.end()
    depth = 1
    q = False
    while i < len(line):
        c = line[i]
        if c == '"':
            q = not q
        elif not q:
            if c == '(':
                depth += 1
            elif c == ')':
                depth -= 1
                if depth == 0:
                    return line[m.end():i]
        i += 1
    return None

def parse_nss(text):
    """NSS ソース -> テキスト行リスト（表示順）"""
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    lines = text.split('\n')
    out = []
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        st = line.strip()
        if '<PRE' in line:
            body = []
            after = line.split('>', 1)[1] if '>' in line else ''
            body.append(after)
            i += 1
            while i < n and '</PRE>' not in lines[i]:
                body.append(lines[i])
                i += 1
            if i < n:
                body.append(lines[i].split('</PRE>')[0])
            b = '\n'.join(body)
            b = re.sub('//[^\\n]*', '', b)
            b = re.sub('^\\s*\\[[A-Za-z0-9_]*\\]?\\s*$', '', b, flags=re.M)
            b = re.sub('\\{[^{}]*\\}', '', b)
            b = CLICK.sub('\n\n', b)
            for chunk in re.split('\\n[ \\u3000]*\\n', b):
                if JP.search(chunk) or '「' in chunk or '」' in chunk:
                    t = clean_text(chunk)
                    if t:
                        out.append(t)
            i += 1
            continue
        if not (st.startswith('//') or st.startswith('...') or st.startswith('#')):
            for fn in ('CreateTextEX', 'CreateText'):
                a = find_call(line, fn)
                if a:
                    ss = str_args(a)
                    if ss and JP.search(ss[-1]):
                        t = clean_text(ss[-1])
                        if t:
                            out.append(t)
            for fn in ('SetChoice02', 'SetChoice03'):
                a = find_call(line, fn)
                if a:
                    for s in str_args(a):
                        t = clean_text(s)
                        if t and JP.search(t):
                            out.append(t)
            a = find_call(line, 'CreateChoice')
            if a:
                for s in str_args(a):
                    t = clean_text(s)
                    if t and JP.search(t):
                        out.append(t)
            for fn in ('TextMirror01', 'TextMirror02'):
                a = find_call(line, fn)
                if a:
                    ss = str_args(a)
                    if ss:
                        t = clean_text(ss[0])
                        if t and JP.search(t):
                            out.append(t)
            a = None
        i += 1
    return out

def numkey(fn):
    m = re.match('([a-z]+)(\\d+)', fn)
    return (m.group(1), int(m.group(2)), fn) if m else ('zzz', 10 ** 9, fn)

def main():
    src = sys.argv[1] if len(sys.argv) > 1 else '.'
    outpath = sys.argv[2] if len(sys.argv) > 2 else 'out.txt'
    files = npa_extract(os.path.join(src, 'nss.npa'), DJANGO)
    scripts = {k: v.decode('cp932', 'replace') for k, v in files.items()}
    main_order = sorted([f for f in scripts if re.match('l[abc]\\d+', f)], key=numkey)
    main_order = [f for f in main_order if not f.startswith('la0000')]
    extra_order = sorted([f for f in scripts if f.startswith('extra') and f != 'extra_function.nss'], key=numkey)
    sys_order = ['boot.nss'] + sorted([f for f in scripts if f.startswith('sys_')])
    result = []
    stats = {}
    for f in main_order + extra_order + sys_order:
        if f not in scripts:
            continue
        ls = parse_nss(scripts[f])
        stats[f] = len(ls)
        result.extend(ls)
    os.makedirs(os.path.dirname(os.path.abspath(outpath)), exist_ok=True)
    with open(outpath, 'w', encoding='utf-8-sig', newline='\n') as fh:
        fh.write('\n'.join(result) + '\n')
    print('files=%d lines=%d' % (len(stats), len(result)))
    for f in main_order + extra_order + sys_order:
        if f in stats:
            print('  %6d  %s' % (stats[f], f))
if __name__ == '__main__':
    main()
