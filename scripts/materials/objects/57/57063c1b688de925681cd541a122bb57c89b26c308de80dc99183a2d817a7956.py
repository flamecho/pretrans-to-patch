raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, zlib, re, os
OUT = _ptp_config.value('input_2690f97d31')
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
MARKERS_U16 = ['刑一', '源馬', '白狼', '碧井', '守矢', 'ヴァンパイア', 'オメガ', 'maliescenario', 'g_index', '_ms_message']
MARK_ASCII = [b'MALIE_NAME', b'_ms_message', b'maliescenario', b'g_index', b'malie', b'EXEC']
print('=== ascii markers ===')
for m in MARK_ASCII:
    poss = [i for i in range(len(mem)) if mem.startswith(m, i)][:5]
    if poss:
        print(f"  {m!r}: {len(poss)} e.g. {[hex(x) for x in poss]} va={[hex(va_of(x)) if va_of(x) else '?' for x in poss]}")
print('=== u16 markers ===')
for s in MARKERS_U16:
    b = s.encode('utf-16-le')
    p = mem.find(b)
    if p >= 0:
        print(f"  {s!r}: found @{p:#x} va={(hex(va_of(p)) if va_of(p) else '?')} ctx={mem[max(0, p - 16):p + 48]!r}")
    else:
        print(f'  {s!r}: -')
print('=== zlib sweep ===')
cnt = 0
ok = 0
for hdr in (b'x\x01', b'x\x9c', b'x\xda', b'x^'):
    s0 = 0
    while True:
        p = mem.find(hdr, s0)
        if p < 0:
            break
        s0 = p + 1
        cnt += 1
        if ok >= 4:
            continue
        try:
            o = zlib.decompressobj(15)
            out = o.decompress(mem[p:p + (1 << 22)], 40000000)
            if len(out) > 200000:
                ok += 1
                print(f"  ZLIB @{p:#x} va={(hex(va_of(p)) if va_of(p) else '?')} -> {len(out):,} bytes head={out[:12].hex()}")
                open(os.path.join(OUT, 'z_%08x.bin' % p), 'wb').write(out)
        except Exception:
            pass
print('zlib candidates', cnt, 'success', ok)
print('=== sample long UTF-16 JP runs ===')
pat = re.compile('(?:[\u3040-ヿ一-鿿\u3000-〿\uff00-\uffef]{6,})'.encode('utf-16-le'))
found = 0
for m in pat.finditer(mem):
    s = m.group().decode('utf-16-le', 'replace')
    print('  ', s[:60])
    found += 1
    if found > 12:
        break
print('jp runs(shown)', found)
