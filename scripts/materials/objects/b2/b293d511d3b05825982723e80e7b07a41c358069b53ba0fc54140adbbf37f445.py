# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Butterfly Gloss (WillPlus / AdvHD) text extractor.

Disc set:
  DKGDISC1.iso     : base game  -> Rio.arc   (199 WSC scripts)
  DKGAPPEND.iso    : 'After Love' patch -> RIO+.arc (OMK_A02/A03/C02/C03)

Engine : WillPlus / AdvHD  (.wsc bytecode, arc 'ext-group' container)
Cipher : every byte of a WSC file is rotl_8(c, 6)  (decrypt = rotl_8(c, 6))
Text   : op41 = narration line ; op42 = speaker+line ; op02 = choices
Line   : one message box == one line. literal '\\n' (0x5C 0x6E) = soft break -> merged.
"""
import struct, re, sys, os

def rotl8(c, n):
    return (c << n | c >> 8 - n) & 255

def decrypt(b):
    return bytes((rotl8(c, 6) for c in b))
GENERIC = {3: 7, 6: 5, 8: 2, 10: 1, 12: 3, 34: 4, 38: 2, 69: 4, 71: 2, 73: 3, 79: 4, 81: 5, 82: 2, 116: 2, 130: 3, 131: 1, 132: 1, 139: 1, 226: 1, 184: 3, 48: 4, 78: 4, 98: 1, 133: 2, 134: 2, 136: 3, 137: 1, 138: 1, 140: 3, 142: 1, 188: 4, 189: 2, 190: 1, 229: 1, 74: 6, 75: 16, 177: 5, 104: 9, 101: 8, 103: 8, 102: 18, 76: 8, 99: 3, 185: 3, 100: 8, 166: 1, 25: 5, 77: 13, 208: 9, 40: 5, 255: 8, 180: 12, 228: 2, 118: 17, 1: 10, 168: 16, 11: 2, 5: 2, 112: 8, 41: 4, 181: 7, 85: 1, 187: 1, 44: 12, 141: 1, 4: 0, 114: 1, 179: 2, 230: 2, 13: 7}
STRING = {80: 0, 84: 0, 97: 1, 115: 9, 182: 2, 9: 2, 224: 0, 65: 4, 67: 6, 70: 9, 72: 11, 35: 9, 33: 10, 7: 0, 178: 2, 37: 11, 186: 11}
DOUBLESTRING = {66: 5}

def parse_arc(d):
    num = struct.unpack_from('<I', d, 0)[0]
    exts = []
    p = 4
    for _ in range(num):
        ext = d[p:p + 4].split(b'\x00')[0].decode('cp932', 'replace')
        cnt, st = struct.unpack_from('<II', d, p + 4)
        p += 12
        exts.append((ext, cnt, st))
    out = {}
    for ext, cnt, st in exts:
        q = st
        for _ in range(cnt):
            name = d[q:q + 13].split(b'\x00')[0].decode('cp932', 'replace')
            ln, so = struct.unpack_from('<II', d, q + 13)
            q += 21
            out[name] = (ext, ln, so)
    return out

def walk(b):
    i = 0
    n = len(b)
    while i < n:
        op = b[i]
        i += 1
        try:
            if op == 2:
                nch = struct.unpack_from('<H', b, i)[0]
                i += 2
                ch = []
                for _ in range(nch):
                    i += 2
                    s1 = b[i:b.index(b'\x00', i)]
                    i += len(s1) + 1
                    i += 4
                    s2 = b[i:b.index(b'\x00', i)]
                    i += len(s2) + 1
                    ch.append((s1, s2))
                yield (op, ch)
            elif op in STRING:
                i += STRING[op]
                s = b[i:b.index(b'\x00', i)]
                i += len(s) + 1
                yield (op, [s])
            elif op in GENERIC:
                i += GENERIC[op]
            elif op in DOUBLESTRING:
                i += DOUBLESTRING[op]
                s1 = b[i:b.index(b'\x00', i)]
                i += len(s1) + 1
                s2 = b[i:b.index(b'\x00', i)]
                i += len(s2) + 1
                yield (op, [s1, s2])
            else:
                return
        except Exception:
            return

def clean(t):
    t = re.sub('[\\x00-\\x1f]', '', t)
    t = t.replace('%K%P', '').replace('%K', '').replace('%P', '').replace('%O', '')
    t = re.sub('(?:\\\\n)+[ \\u3000]*', '', t)
    t = t.strip(' \u3000\t')
    m = re.match('^【[^】]*】[ \\u3000]*', t)
    if m:
        t = t[m.end():].strip(' \u3000\t')
    return t

def messages_of(b):
    out = []
    for op, ss in walk(b):
        if op == 65:
            t = clean(ss[0].decode('cp932', 'replace'))
            if t:
                out.append(t)
        elif op == 66:
            t = clean(ss[1].decode('cp932', 'replace'))
            if t:
                out.append(t)
        elif op == 2:
            for s1, s2 in ss:
                t = clean(s1.decode('cp932', 'replace'))
                if t:
                    out.append(t)
    return out

def extract_arc(path, order_key):
    d = open(path, 'rb').read()
    ents = parse_arc(d)
    names = [n for n in ents if order_key(n) >= 0]
    names.sort(key=lambda n: (order_key(n), n))
    out = []
    for n in names:
        ext, ln, so = ents[n]
        if ext != 'WSC':
            continue
        out += messages_of(decrypt(d[so:so + ln]))
    return out

def write_txt(path, lines):
    with open(path, 'wb') as f:
        f.write(b'\xef\xbb\xbf')
        f.write(('\n'.join(lines) + '\n').encode('utf-8'))
if __name__ == '__main__':
    base = sys.argv[1]
    outdir = sys.argv[2]

    def k(n):
        for i, p in enumerate(('BG_', 'BGA_', 'BGC_', 'OMK_')):
            if n.startswith(p):
                return i
        return -1
    lines = extract_arc(base, k)
    os.makedirs(outdir, exist_ok=True)
    write_txt(os.path.join(outdir, 'Butterfly Gloss_全文本.txt'), lines)
    print('base lines:', len(lines))
