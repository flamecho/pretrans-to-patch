raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, io, re
from collections import Counter, OrderedDict, defaultdict
DATA = _ptp_config.value('input_a4c5265762')

def mzx0_decompress(data, inlen, exlen, xorff=True):
    key = 255
    out = bytearray()
    ring = [b'\xff\xff'] * 64 if xorff else [b'\x00\x00'] * 64
    ring_w = 0
    f = io.BytesIO(data)
    clear = 0
    last = b'\xff\xff' if xorff else b'\x00\x00'
    while len(out) < exlen:
        if f.tell() >= inlen:
            break
        if clear <= 0:
            clear = 4096
            last = b'\xff\xff' if xorff else b'\x00\x00'
        flags = f.read(1)[0]
        clear -= 1 if flags & 3 == 2 else flags // 4 + 1
        if flags & 3 == 0:
            out += last * (flags // 4 + 1)
        elif flags & 3 == 1:
            k = 2 * (f.read(1)[0] + 1)
            for _ in range(flags // 4 + 1):
                last = bytes(out[len(out) - k:len(out) - k + 2])
                out += last
        elif flags & 3 == 2:
            last = ring[flags // 4]
            out += last
        else:
            for _ in range(flags // 4 + 1):
                b = f.read(2)
                if xorff:
                    b = bytes((x ^ key for x in b))
                last = bytes(b)
                ring[ring_w] = last
                ring_w = (ring_w + 1) % 64
                out += last
    del out[exlen:]
    return bytes(out)

def gen(blk):
    ofs_low, ofs_high, ss, sl = struct.unpack('<HHHH', blk)
    off = 2048 * ((ofs_high & 61440) << 4 | ofs_low)
    size = 2048 * ss if sl == 0 else 2048 * (ss - 1) & 4294901760 | sl
    return (off, size)
h = open(DATA + 'allscr.hed', 'rb').read()
m = open(DATA + 'allscr.mrg', 'rb').read()
n = len(h) // 8
names = []
i = 0
while i + 32 <= len(m):
    rec = m[i:i + 32]
    if rec[30:32] == b'\r\n':
        names.append(rec[:30].rstrip(b'\x00').decode('cp932', 'replace'))
        i += 32
    else:
        break
scripts = []
for k in range(n):
    off, size = gen(h[k * 8:k * 8 + 8])
    if m[off:off + 4] == b'MZX0':
        sig, exlen = struct.unpack('<LL', m[off:off + 8])
        dec = mzx0_decompress(m[off + 8:off + size], size - 8, exlen, xorff=True)
        scripts.append(dec.decode('cp932', 'replace'))
inst_re = re.compile('^_([A-Za-z0-9]+)\\((.*)\\)$', re.S)
samples = defaultdict(list)
cmdcount = Counter()
alltext = []
for tx in scripts:
    for instr in tx.split(';'):
        instr = instr.strip()
        if not instr:
            continue
        mm = inst_re.match(instr)
        if not mm:
            samples['NO_MATCH'].append(instr)
            continue
        cmd = mm.group(1)
        base = re.sub('[0-9a-f]{4,}$', '*', cmd)
        cmdcount[base] += 1
        if len(samples[base]) < 4:
            samples[base].append(mm.group(2))
for c in ['ZM*', 'MTLK', 'STZM', 'MSAD', 'SELR', 'SELD', 'LVSV', 'MSAV', 'STCN', 'STCH', 'STCC', 'STFC', 'STCF', 'STGS', 'STCL', 'STBS', 'NO_MATCH']:
    print('====', c, 'count', cmdcount.get(c, 0))
    for s in samples.get(c, [])[:4]:
        print('     ', repr(s[:200]))
ph = Counter()
for tx in scripts:
    for instr in tx.split(';'):
        mm = inst_re.match(instr.strip())
        if not mm:
            continue
        if re.match('^ZM', mm.group(1)):
            t = mm.group(2)
            for ch in t:
                if ch in '%@#$&\\^':
                    ph[ch] += 1
print('placeholders in ZM:', ph)
