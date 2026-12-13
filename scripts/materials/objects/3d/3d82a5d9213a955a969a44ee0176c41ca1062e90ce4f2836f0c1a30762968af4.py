"""Entis CSX (Cotopha) text extractor — 自律機動戦車イヅナ / TEA-CROWN.

Records: call opcode `08 <n:u8> <argc:u32> <callee>`; arguments are pushed
beforehand as `02 00 04 <i32>` (int) / `02 00 06 <u32 len> <utf16le>` (string);
`02 03 04 <u32 id> 03 ff` is a named-variable reference (14=surname,15/16=given).
Message calls use callee index 696, chapter titles 529, choice items 46.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, re, sys, io
PATH = sys.argv[1] if len(sys.argv) > 1 else 'iduna_dec.csx'
OUT = sys.argv[2] if len(sys.argv) > 2 else 'izuna_raw.txt'
NAMES = {14: '朝倉', 15: '総一郎', 16: '晶乃', 17: 'アキノ'}
ASSET = re.compile('^[A-Za-z0-9_./\\\\+-]+\\.(mio|eri|wav|ogg|bmp|png|dat)$')
d = open(PATH, 'rb').read()

def sections():
    size = struct.unpack_from('<Q', d, 56)[0]
    p = 64
    out = {}
    while p < 64 + size:
        sid = d[p:p + 8].rstrip(b'\x00 ').decode()
        n = struct.unpack_from('<Q', d, p + 8)[0]
        out[sid] = (p + 16, n)
        p += 16 + n
    return out
S = sections()
IMG, IMGLEN = S['image']
img = d[IMG:IMG + IMGLEN]

def clean(s):
    out = []
    i, n = (0, len(s))
    while i < n:
        c = s[i]
        if c != '\\':
            out.append(c)
            i += 1
            continue
        if s[i:i + 3] == '\\r;':
            j = s.find(';', i + 3)
            k = s.find(':', j + 1) if j >= 0 else -1
            if j < 0 or k < 0:
                i += 1
                continue
            out.append(s[i + 3:j])
            i = k + 1
            continue
        if s[i:i + 2] == '\\n':
            i += 2
            if i < n and s[i] == ':':
                i += 1
            while i < n and s[i] in '\u3000\t ':
                i += 1
            continue
        m = re.match('\\\\(center|ce|v|s|c)(?:[;:])', s[i:])
        if not m:
            out.append(c)
            i += 1
            continue
        cmd = m.group(1)
        if cmd == 'n':
            i += 2
            if i < n and s[i] == ':':
                i += 1
            while i < n and s[i] in '\u3000\t ':
                i += 1
            continue
        if cmd == 'v':
            mm = re.match('\\\\v;[+-]?\\d+[:\\s]?', s[i:])
            if mm:
                i += len(mm.group(0))
                continue
        j = s.find(':', i)
        i = j + 1 if j >= 0 else i + len(m.group(0))
    return ''.join(out)

def is_namey(s):
    return s == '' or (len(s) <= 24 and (not re.search('[「」『』！？。…、，）］〕〉》＞＜]', s)))

def pick(items):
    a = list(items)
    while len(a) > 1 and is_namey(a[-1]):
        a.pop()
    return ''.join(a)
records = []
items = []
i = 0
L = len(img)
while i < L - 8:
    if img[i:i + 3] == b'\x02\x00\x06':
        ln = struct.unpack_from('<I', img, i + 3)[0]
        if ln < 4000 and i + 7 + 2 * ln <= L:
            s = img[i + 7:i + 7 + 2 * ln].decode('utf-16le', 'replace')
            if s and (not ASSET.match(s)) and (not re.match('^[A-Za-z0-9_]+$', s)):
                items.append(s)
            i += 7 + 2 * ln
            continue
        i += 1
        continue
    if img[i:i + 3] == b'\x02\x00\x04':
        i += 7
        continue
    if img[i:i + 3] == b'\x02\x03\x04' and img[i + 7:i + 9] == b'\x03\xff':
        nid = struct.unpack_from('<I', img, i + 3)[0]
        items.append(NAMES.get(nid, ''))
        i += 9
        continue
    if img[i] == 8:
        k = img[i + 1]
        if 1 <= k <= 16:
            q = i + 6
            if img[q:q + 4] == b'\x00\x00\x00\x80':
                idx = struct.unpack_from('<I', img, q + 4)[0]
                if img[q + 8] == 1:
                    text = pick(items)
                    if text.strip() and idx in (696, 529, 46):
                        records.append((i, idx, text))
                    items = []
                    i = q + 9
                    continue
        i += 1
        continue
    i += 1
lines = []
msgs = titles = choices = 0
for off, idx, text in sorted(records, key=lambda r: r[0]):
    t = clean(text)
    if not t.strip():
        continue
    if t.startswith('画面内をクリックするとクリアセーブ作成画面に移動します'):
        continue
    if t.startswith('◆') or t.startswith('※'):
        continue
    if idx == 696:
        msgs += 1
    elif idx == 529:
        titles += 1
    else:
        choices += 1
    lines.append(t)
with io.open(OUT, 'w', encoding='utf-8', newline='\n') as f:
    for l in lines:
        f.write(l + '\n')
print('msgs %d titles %d choices %d -> lines %d' % (msgs, titles, choices, len(lines)))
