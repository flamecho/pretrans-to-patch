# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""WillPlus / AdvHD (.wsc bytecode) shared engine.

Canonical, cross-title reusable core for the BlackButterfly "Dousei Kareshi"
series (Butterfly Rouge / Butterfly Gloss) and any other Will/AdvHD title.

Container (".arc", 'ext-group' format)
    u32 extGroupCount
    per group : [ext 4B][entryCount u32][tableOffset u32]
    per entry : [name 13B][size u32][offset u32]        (21 B / entry)

Cipher
    every byte of a WSC file is  rotl_8(c, 6)   (decrypt == encrypt)

Bytecode
    opcode walk driven by the wareya/will table (see tools/will/wsc.cpp),
    extended with this-series opcodes (0x61 len1, 0xE6 len2, 0x0D len7).

Displayable text opcodes
    0x41 GOODSTRING (4 params)  -> narration
    0x42 DOUBLESTRING (5)       -> speaker name + line  (emit line only)
    0x02 choices                -> u16 n, per item {2B, text\\0, 4B, script\\0}
"""
import struct, re, os, sys

def rotl8(c, n):
    return (c << n | c >> 8 - n) & 255

def decrypt(b):
    """WSC content -> readable Will/AdvHD bytecode."""
    return bytes((rotl8(c, 6) for c in b))
GENERIC = {3: 7, 6: 5, 8: 2, 10: 1, 12: 3, 34: 4, 38: 2, 69: 4, 71: 2, 73: 3, 79: 4, 81: 5, 82: 2, 116: 2, 130: 3, 131: 1, 132: 1, 139: 1, 226: 1, 184: 3, 48: 4, 78: 4, 98: 1, 133: 2, 134: 2, 136: 3, 137: 1, 138: 1, 140: 3, 142: 1, 188: 4, 189: 2, 190: 1, 229: 1, 74: 6, 75: 16, 177: 5, 104: 9, 101: 8, 103: 8, 102: 18, 76: 8, 99: 3, 185: 3, 100: 8, 166: 1, 25: 5, 77: 13, 208: 9, 40: 5, 255: 8, 180: 12, 228: 2, 118: 17, 1: 10, 168: 16, 11: 2, 5: 2, 112: 8, 41: 4, 181: 7, 85: 1, 187: 1, 44: 12, 141: 1, 4: 0, 114: 1, 179: 2, 169: 1, 230: 2, 13: 7}
STRING = {80: 0, 84: 0, 97: 1, 115: 9, 182: 2, 9: 2, 224: 0, 65: 4, 67: 6, 70: 9, 72: 11, 35: 9, 33: 10, 7: 0, 178: 2, 37: 11, 186: 11}
DOUBLESTRING = {66: 5}

def parse_arc(d):
    """Return {name: (ext, size, offset)}."""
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
    """Yield (op, [strings]) for text-bearing ops; consume others silently.

    Text record:  op41 -> [text];  op42 -> [name, line];  op02 -> [(choice, script), ...]
    Text records carry their own NUL terminators, so scanning never desyncs.
    """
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
                    i += 3
                    op2 = b[i]
                    i += 1
                    s2 = b''
                    if op2 in STRING:
                        i += STRING[op2]
                        s2 = b[i:b.index(b'\x00', i)]
                        i += len(s2) + 1
                    elif op2 in GENERIC:
                        i += GENERIC[op2]
                    elif op2 in DOUBLESTRING:
                        i += DOUBLESTRING[op2]
                        j = b.index(b'\x00', i)
                        i = j + 1
                        s2 = b[i:b.index(b'\x00', i)]
                        i += len(s2) + 1
                    else:
                        return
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
    """One message box == one line.  Emits narration + dialogue + choices."""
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

def extract_arc(path, name_key, ext='WSC'):
    """Extract lines from an .arc, keeping entries for which name_key(name) >= 0.

    name_key returns an integer sort bucket (-1 to exclude).
    """
    d = open(path, 'rb').read()
    ents = parse_arc(d)
    names = [n for n in ents if name_key(n) >= 0]
    names.sort(key=lambda n: (name_key(n), n))
    out = []
    for n in names:
        e, ln, so = ents[n]
        if ext and e != ext:
            continue
        out += messages_of(decrypt(d[so:so + ln]))
    return out

def write_txt(path, lines):
    with open(path, 'wb') as f:
        f.write(b'\xef\xbb\xbf')
        f.write(('\n'.join(lines) + '\n').encode('utf-8'))
