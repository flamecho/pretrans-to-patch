raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, io, re
from collections import Counter, defaultdict
DATA = _ptp_config.value('input_563d3a521c')

def mzx0(data, inlen, exlen, xorff=True):
    key = 255
    out = bytearray()
    ring = [b'\xff\xff'] * 64 if xorff else [b'\x00\x00'] * 64
    rw = 0
    f = io.BytesIO(data)
    cl = 0
    last = b'\xff\xff' if xorff else b'\x00\x00'
    while len(out) < exlen:
        if f.tell() >= inlen:
            break
        if cl <= 0:
            cl = 4096
            last = b'\xff\xff' if xorff else b'\x00\x00'
        fl = f.read(1)[0]
        cl -= 1 if fl & 3 == 2 else fl // 4 + 1
        if fl & 3 == 0:
            out += last * (fl // 4 + 1)
        elif fl & 3 == 1:
            k = 2 * (f.read(1)[0] + 1)
            for _ in range(fl // 4 + 1):
                last = bytes(out[len(out) - k:len(out) - k + 2])
                out += last
        elif fl & 3 == 2:
            last = ring[fl // 4]
            out += last
        else:
            for _ in range(fl // 4 + 1):
                b = f.read(2)
                b = bytes((x ^ key for x in b)) if xorff else b
                last = bytes(b)
                ring[rw] = last
                rw = (rw + 1) % 64
                out += last
    del out[exlen:]
    return bytes(out)

def gen(b):
    ol, oh, ss, sl = struct.unpack('<HHHH', b)
    off = 2048 * ((oh & 61440) << 4 | ol)
    size = 2048 * ss if sl == 0 else 2048 * (ss - 1) & 4294901760 | sl
    return (off, size)
h = open(DATA + 'allscr.hed', 'rb').read()
m = open(DATA + 'allscr.mrg', 'rb').read()
names = []
i = 0
while i + 32 <= len(m):
    r = m[i:i + 32]
    if r[30:32] == b'\r\n':
        names.append(r[:30].rstrip(b'\x00').decode('cp932', 'replace'))
        i += 32
    else:
        break
scrs = {}
for k in range(len(h) // 8):
    off, size = gen(h[k * 8:k * 8 + 8])
    if m[off:off + 4] == b'MZX0':
        sig, exlen = struct.unpack('<LL', m[off:off + 8])
        scrs[names[len(scrs)]] = mzx0(m[off + 8:off + size], size - 8, exlen).decode('cp932', 'replace')
cmd_re = re.compile('^_([A-Za-z0-9]+)\\(')
tail = defaultdict(Counter)
atn_ctx = []
caret = 0
for nidx, (nm, tx) in enumerate(scrs.items()):
    for tok in tx.split(';'):
        tok = tok.strip()
        if not tok:
            continue
        mm = cmd_re.match(tok)
        if not mm:
            continue
        cmd = re.sub('[0-9a-f]{4,}$', '*', mm.group(1))
        t = len(tok) - len(tok.rstrip(')'))
        tail[cmd][t] += 1
        if cmd in ('ZM*', 'MSAD'):
            body = tok[tok.index('(') + 1:]
            body = body.rstrip(')')
            for mm2 in re.finditer('@.', body):
                atn_ctx.append((cmd, body[max(0, mm2.start() - 25):mm2.start() + 25]))
            caret += body.count('^')
print('=== trailing ) counts per command ===')
for c in ['ZM*', 'MSAD', 'MTLK', 'SELR', 'SELD', 'LVSV', 'STBG', 'STCC', 'FADS', 'MPLY', 'WTVT', 'STZM', 'STGS', 'STFC', 'STCN', 'VPLY', 'GOTS', 'ATSV', 'ZZ*']:
    print('  %-8s %s' % (c, dict(tail[c])))
print('total ^ (in-box linebreak):', caret)
print('total @? occurrences:', len(atn_ctx))
cc = Counter((a[1][a[1].find('@'):a[1].find('@') + 2] for a in atn_ctx))
print('marker kinds:', cc)
print('--- sample @ contexts (first 30) ---')
for cmd, ctx in atn_ctx[:30]:
    print('   [%s] %r' % (cmd, ctx))
