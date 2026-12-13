raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, zlib, os, re
OUT = _ptp_config.value('input_9daf8eee9b')
mem = open(os.path.join(OUT, 'mem.bin'), 'rb').read()
idx = []
for line in open(os.path.join(OUT, 'index.txt')):
    a, s, o = line.split()
    idx.append((int(a, 16), int(s, 16), int(o, 16)))
print('dump', len(mem), 'regions', len(idx))

def va_of(off):
    for a, s, o in idx:
        if o <= off < o + s:
            return a + (off - o)
    return None
NAMES = ['守矢', '刑一', '源馬', '白狼', '碧井', 'ハインリヒ', '有村', '渋川', '熊打', '古谷', '豪沢', '不渡', '村雨', '夜乙女', 'ヴァンパイア', 'オメガ']
print('=== OmegaVampire name markers (UTF-16) ===')
for s in NAMES:
    b = s.encode('utf-16-le')
    p = mem.find(b)
    print(f"  {s}: {('@%#x va=%s' % (p, hex(va_of(p))) if p >= 0 else '-')}")
MALIE = ['g_index', 'MALIE_NAME', '_ms_message', 'maliescenario', 'chapter']
print('=== Malie markers ===')
for s in MALIE:
    for enc in ('ascii', 'utf-16-le'):
        b = s.encode(enc)
        p = mem.find(b)
        if p >= 0:
            print(f'  {s}/{enc}: @{p:#x} va={hex(va_of(p))}')
u32 = struct.pack('<I', 2147483666)
pos = 0
c = 0
samples = []
while True:
    p = mem.find(u32, pos)
    if p < 0:
        break
    pos = p + 1
    c += 1
    if len(samples) < 6:
        samples.append((p, va_of(p), mem[max(0, p - 24):p + 40]))
print('0x80000012 count', c)
for p, va, ctx in samples:
    print(f"  @{p:#x} va={(hex(va) if va else '?')} ctx={ctx!r}")
print('=== zlib sweep ===')
found = 0
for hdr in (b'x\x01', b'x\x9c', b'x\xda', b'x^'):
    s0 = 0
    while True:
        p = mem.find(hdr, s0)
        if p < 0:
            break
        s0 = p + 1
        try:
            o = zlib.decompressobj(15)
            out = o.decompress(mem[p:p + (1 << 23)], 60000000)
            if len(out) > 1000000:
                fn = os.path.join(OUT, 'z_%08x.bin' % p)
                open(fn, 'wb').write(out)
                print(f"  ZLIB @{p:#x} va={(hex(va_of(p)) if va_of(p) else '?')} -> {len(out):,}B saved {fn} head={out[:16].hex()}")
                found += 1
                if found > 6:
                    break
        except Exception:
            pass
    if found > 6:
        break
print('zlib found', found)
print('=== long UTF-16 JP runs (sample) ===')
pat = re.compile('(?:[\u3040-ヿ一-鿿\u3000-〿\uff00-\uffef―…○●]{8,})'.encode('utf-16-le'))
import re
n = 0
for m in pat.finditer(mem):
    print('  ', m.group().decode('utf-16-le', 'replace')[:70])
    n += 1
    if n > 10:
        break
print('jp runs shown', n)
