raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, glob, os, collections, sys
SCD = _ptp_config.value('input_73939068c9')
OUT = '提取结果/[PSP-JP]エンケルトビレット.txt'
SUR = '岡沢'
GIV = '美鳥'

def recs(b):
    o = 0
    while o + 4 <= len(b):
        t, sz = struct.unpack_from('<HH', b, o)
        if sz < 4 or o + sz > len(b):
            return
        yield (o, t, b[o + 4:o + sz])
        o += sz

def msg(p):
    if len(p) < 18:
        return None
    vl = struct.unpack_from('<H', p, 10)[0]
    q = 12 + vl
    if q + 2 > len(p):
        return None
    nl = struct.unpack_from('<H', p, q)[0]
    for dd in (0, -1, 1, -2, 2):
        n = nl + dd
        s = q + 2 + n
        if n < 0 or s + 2 > len(p):
            continue
        tl = struct.unpack_from('<H', p, s)[0]
        if tl > 0 and s + 2 + tl <= len(p) and (p[s + 2 + tl:] == b'\x00' * (len(p) - s - 2 - tl)):
            return p[s + 2:s + 2 + tl]
    return None
d = open(_ptp_config.value('input_3393539a8c'), 'rb').read()
cnt = struct.unpack_from('<I', d, 0)[0]
o = 4
menus = collections.defaultdict(dict)
ginfo = {}
while o < len(d) and len(ginfo) < cnt:
    sz = struct.unpack_from('<I', d, o)[0]
    sid = struct.unpack_from('<I', d, o + 4)[0]
    idx = struct.unpack_from('<I', d, o + 8)[0]
    n = struct.unpack_from('<I', d, o + 12)[0]
    p = o + 56
    opts = []
    for k in range(n):
        L = struct.unpack_from('<I', d, p)[0]
        opts.append(d[p + 4:p + 4 + L].decode('cp932', 'replace'))
        p += 4 + L
    ginfo[sid * 8 + idx] = (sid, idx, n, opts)
    menus[sid][idx] = opts
    o += sz

def clean(s):
    s = s.replace('\x00', '')
    s = s.replace('\\', '')
    s = s.replace('%', SUR).replace('&', GIV)
    return s.strip()
lines = []
stat = collections.Counter()
placed = collections.Counter()
unmatched = []
placed_keys = set()
for f in sorted(glob.glob(SCD + '/*.SCD'), key=lambda x: int(os.path.basename(x)[:-4])):
    sid = int(os.path.basename(f)[:-4])
    b = open(f, 'rb').read()
    k = 0
    for ro, t, p in recs(b):
        if t in (16, 17):
            raw = msg(p)
            if raw is None:
                unmatched.append((os.path.basename(f), ro, t))
                continue
            s = clean(raw.decode('cp932', 'replace'))
            if s == '':
                stat['empty'] += 1
                continue
            lines.append(s)
            stat['text'] += 1
        elif t in (97, 103):
            if t == 103:
                nb = (len(p) - 4) // 2
                if (len(p) - 4) % 2 or nb != 6:
                    unmatched.append((os.path.basename(f), ro, 103))
                    k += 1
                    continue
            opts = menus.get(sid, {}).get(k)
            if opts is None:
                stat['menu_unmatched'] += 1
                unmatched.append((os.path.basename(f), ro, 97))
                k += 1
                continue
            for op in opts:
                lines.append(clean(op))
                stat['opt'] += 1
            placed[sid] += 1
            placed_keys.add(sid * 8 + k)
            k += 1
orphan = [(v[0], v[1], v[2], v[3]) for kk, v in ginfo.items() if kk not in placed_keys]
os.makedirs('提取结果', exist_ok=True)
txt = '\n'.join(lines) + '\n'
open(OUT, 'w', encoding='utf-8-sig', newline='\n').write(txt)
print('lines', len(lines), 'text', stat['text'], 'opt', stat['opt'], 'empty', stat['empty'], 'menu_unmatched', stat['menu_unmatched'], 'parse_fail', len(unmatched))
print('menus placed', sum(placed.values()), 'scenes', len(placed))
print('unmounted', len(orphan))
for x in orphan:
    print('  ', x[0], x[1], x[2], x[3][:3])
print('amp_left', sum((1 for l in lines if '&' in l or '%' in l)))
print('quote', sum((l.count('「') + l.count('『') for l in lines)), sum((l.count('」') + l.count('』') for l in lines)))
