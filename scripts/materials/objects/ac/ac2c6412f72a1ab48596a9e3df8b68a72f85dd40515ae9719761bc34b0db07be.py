raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, zlib
P = 'iso/PSP_GAME/USRDIR/KOEID0.BIN'
f = open(P, 'rb')
rows = [l.split('\t') for l in open('names0.txt', encoding='utf-8').read().splitlines()]

def get(i):
    idx, name, a, off, size = rows[i]
    off = int(off)
    size = int(size)
    f.seek(off)
    blob = f.read(max(size, 1))
    if blob[:1] == b'x':
        try:
            return zlib.decompress(blob)
        except Exception:
            return blob
    return blob
ELF = open('iso/SYSDIR/BOOT.BIN', 'rb').read()
KEYVA = 1521536
KEYOFF = KEYVA + 84
KEY = ELF[KEYOFF:KEYOFF + 55]
print('key @fileoff %x = %s' % (KEYOFF, KEY.hex(' ')))

def dec(buf, key=KEY):
    b = bytearray(buf)
    for i in range(len(b)):
        b[i] ^= key[i % 55]
    return bytes(b)
for idx, nm in [(1663, '000000'), (1678, '000015'), (1669, '000006')]:
    d = get(idx)
    hdr = dec(d[8:256])
    body = dec(d[256:])
    print('=== %s len %d' % (nm, len(d)))
    print('  u32@0x04 = %08x   sum(dec hdr) = %08x' % (struct.unpack_from('<I', d, 4)[0], sum(hdr) & 4294967295))
    print('  dec hdr[0x00:0x20]:', hdr[:32].hex(' '))
    print('  dec hdr fields: %s' % [hex(struct.unpack_from('<I', hdr, k)[0]) for k in (0, 4, 8, 12, 16, 20, 24)])
    print('  body[0:80]:', body[:80])
    print('  body dec: %r' % ''.join((chr(c) if 32 <= c < 127 else '.' for c in body[:120])))
