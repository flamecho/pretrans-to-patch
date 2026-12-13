"""Entis CSX (Cotopha) text extractor v2 — 自律機動戦車イヅナ / TEA-CROWN.

v2 = v1 + 脚本ラベル剥離:
  * 制御フロー呼び出し (callee 713/523/697/716/614/612/613 ... ≠ 696/529/46) の
    実引数として現れる `BLOCK@block_0205_01` 形式の文字列は**ラベル表**の一部
    （ジャンプ先定義）。同じ文字列がメッセージ呼び出しの実引数にも混ざるため、
    v1 では本文の先頭に連結されていた。
  * v2 は「非メッセージ呼び出しの実引数かつ LABEL 文法に完全一致」した文字列だけを
    ラベル集合とし、メッセージ実引数から**丸ごと一致**した項目のみ除去する
    （部分一致・部分文字列の切り取りはしない ⇒ 本文中の半角英数/記号は無傷）。

Records: call opcode `08 <n:u8> <argc:u32> <callee>`; arguments are pushed
beforehand as `02 00 04 <i32>` (int) / `02 00 06 <u32 len> <utf16le>` (string);
`02 03 04 <u32 id> 03 ff` is a named-variable reference (14=surname,15/16=given).
Message calls use callee index 696, chapter titles 529, choice items 46.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, re, sys, io
PATH = sys.argv[1] if len(sys.argv) > 1 else 'iduna_dec.csx'
OUT = sys.argv[2] if len(sys.argv) > 2 else 'izuna_raw_v2.txt'
NAMES = {14: '朝倉', 15: '総一郎', 16: '晶乃', 17: 'アキノ'}
ASSET = re.compile('^[A-Za-z0-9_./\\\\+-]+\\.(mio|eri|wav|ogg|bmp|png|dat)$')
LABEL = re.compile('^[A-Z][A-Z0-9_]{1,40}@[^\\s@]{1,40}$')
MSG = (696, 529, 46)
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
calls = []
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
                if img[q + 8] in (1, 2, 9):
                    calls.append((idx, items))
                    if idx in MSG:
                        records.append((i, idx, items))
                    items = []
                    i = q + 9
                    continue
        i += 1
        continue
    i += 1
labelset = set()
for idx, args in calls:
    if idx in MSG:
        continue
    for a in args:
        if LABEL.match(a):
            labelset.add(a)
print('label table: %d strings' % len(labelset))
lines = []
msgs = titles = choices = 0
stripped = 0
dropped = 0
for off, idx, raw in sorted(records, key=lambda r: r[0]):
    keep = [t for t in raw if t not in labelset]
    if len(keep) != len(raw):
        stripped += 1
    if not keep:
        if raw:
            dropped += 1
        continue
    t = clean(''.join(keep) if idx == 46 else pick(keep))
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
print('records=%d label-stripped=%d label-only-dropped=%d' % (len(records), stripped, dropped))
print('msgs %d titles %d choices %d -> lines %d' % (msgs, titles, choices, len(lines)))
