"""Probe: for every message call (696/529/46), dump the pushed-arg buffer and
the immediately preceding non-message call, to classify label strings."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, re, sys
PATH = 'iduna_dec.csx'
d = open(PATH, 'rb').read()
size = struct.unpack_from('<Q', d, 56)[0]
p = 64
S = {}
while p < 64 + size:
    sid = d[p:p + 8].rstrip(b'\x00 ').decode('latin1')
    n = struct.unpack_from('<Q', d, p + 8)[0]
    S[sid] = (p + 16, n)
    p += 16 + n
IMG, IMGLEN = S['image']
img = d[IMG:IMG + IMGLEN]
ASSET = re.compile('^[A-Za-z0-9_./\\\\+-]+\\.(mio|eri|wav|ogg|bmp|png|dat)$')
NAMES = {14: '朝倉', 15: '総一郎', 16: '晶乃', 17: 'アキノ'}
LABEL = re.compile('^([A-Z][A-Z0-9_]*@[^\\s@]{1,32})$')

def parse(i, L, stop=None):
    """yield ('str', text, off) ('name', text, off) ('call', callee, k, off)"""
    items = []
    calls = []
    while i < L - 8:
        if img[i:i + 3] == b'\x02\x00\x06':
            ln = struct.unpack_from('<I', img, i + 3)[0]
            if ln < 4000 and i + 7 + 2 * ln <= L:
                s = img[i + 7:i + 7 + 2 * ln].decode('utf-16le', 'replace')
                if s and (not ASSET.match(s)) and (not re.match('^[A-Za-z0-9_]+$', s)):
                    items.append((s, i))
                i += 7 + 2 * ln
                continue
            i += 1
            continue
        if img[i:i + 3] == b'\x02\x00\x04':
            i += 7
            continue
        if img[i:i + 3] == b'\x02\x03\x04' and img[i + 7:i + 9] == b'\x03\xff':
            nid = struct.unpack_from('<I', img, i + 3)[0]
            items.append((NAMES.get(nid, ''), i))
            i += 9
            continue
        if img[i] == 8:
            k = img[i + 1]
            if 1 <= k <= 16:
                q = i + 6
                if img[q:q + 4] == b'\x00\x00\x00\x80':
                    idx = struct.unpack_from('<I', img, q + 4)[0]
                    if img[q + 8] == 1:
                        yield (idx, k, items, i)
                        items = []
                        i = q + 9
                        continue
            i += 1
            continue
        i += 1
    return
hits = 0
total = 0
ctx = {}
for idx, k, items, off in parse(0, IMGLEN):
    if idx not in (696, 529, 46):
        continue
    total += 1
    labs = [t for t, o in items if LABEL.match(t)]
    if not labs:
        continue
    hits += 1
    if hits <= 8 or hits % 20 == 0:
        print('--- msg#%d off=%d callee=%d k=%d' % (total, off, idx, k))
        for t, o in items:
            print('    off=%-8d %r' % (o, t[:60]))
print('messages=%d with_label_item=%d' % (total, hits))
cnt = {}
labpush = 0
for idx, k, items, off in parse(0, IMGLEN):
    for t, o in items:
        if LABEL.match(t):
            labpush += 1
            cnt[idx] = cnt.get(idx, 0) + 1
print('label-shaped pushes total(seen at call boundary)=', labpush)
print('consumed by callee:', sorted(cnt.items(), key=lambda x: -x[1])[:10])
