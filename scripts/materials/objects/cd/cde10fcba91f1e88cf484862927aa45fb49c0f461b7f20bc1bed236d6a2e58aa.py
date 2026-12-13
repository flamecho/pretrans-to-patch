"""学園ヘタリア Portable 正文提取（VM 级框界）"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, re, unicodedata, collections
sys.path.insert(0, _ptp_config.value('input_7d234aef00'))
from vm3 import tobs, parse, seg_of
OUT = sys.argv[1] if len(sys.argv) > 1 else None
EXC_NAME = re.compile('^(sts_|d00\\.)')

def S(seg, wo):
    o = wo * 4
    if o < 0 or o >= len(seg):
        return None
    e = seg.find(b'\x00', o)
    if e < 0:
        return None
    return seg[o:e].decode('cp932', 'replace')
HW = re.compile('[\\uFF61-\\uFF9F]+')
TAG = re.compile('</?[A-Za-z][^>]{0,24}>')

def conv(s):

    def rep(m):
        t = unicodedata.normalize('NFKC', m.group(0))
        return ''.join((chr(ord(c) - 96) if 12449 <= ord(c) <= 12534 else c for c in t))
    return TAG.sub('', HW.sub(rep, s))

def modname(seg):
    out = []
    off = 0
    while off < len(seg) and len(out) < 4:
        e = seg.find(b'\x00', off)
        if e < 0:
            break
        out.append(seg[off:e].decode('cp932', 'replace'))
        off = e + 1 + 3 & ~3
    for s in out:
        if s.endswith('.sts'):
            return s
    return None
lines = []
stat = collections.Counter()
skipped = []
for p, hd in sorted(tobs):
    ops, end = parse(p, hd)
    if ops is None:
        skipped.append((hex(p), 'parse'))
        continue
    seg = seg_of(p, hd)
    nm = modname(seg)
    if nm is None:
        skipped.append((hex(p), 'noname'))
        continue
    if EXC_NAME.match(nm):
        stat['exc:' + nm] += 1
        continue
    cur = []
    nbox = nline = nopt = 0

    def flush():
        global cur
        if cur:
            t = conv(''.join(cur))
            if t.strip():
                lines.append(t)
        cur = []
    for o, b in ops:
        if len(b) == 6 and b[1] == 75:
            s = S(seg, struct.unpack_from('<H', b, 4)[0])
            if s:
                cur.append(s)
        elif b[0] == 9 and b[1] == 74:
            if cur:
                nbox += 1
                nline += len(cur)
                flush()
        elif b[1] == 84 and b[0] == 4:
            wo = struct.unpack_from('<H', b, 6)[0]
            s = S(seg, wo)
            if s:
                flush()
                lines.append(conv(s))
                nopt += 1
    flush()
    stat['mod'] += 1
    print('%-22s boxes=%4d lines=%4d opt=%3d' % (nm, nbox, nline, nopt))
print('---', dict(((k, v) for k, v in stat.items() if not k.startswith('exc'))))
print('excluded', len([k for k in stat if k.startswith('exc:')]), 'kinds')
print('skipped', skipped)
print('total lines', len(lines))
if OUT:
    with open(OUT, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('wrote', OUT)
