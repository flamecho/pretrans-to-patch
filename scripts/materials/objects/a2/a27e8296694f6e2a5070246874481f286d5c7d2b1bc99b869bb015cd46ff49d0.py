raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import zlib, struct, re, collections
EXE = _ptp_config.value('input_427f9a3c1c')
d = open(EXE, 'rb').read()
print('exe', len(d))
MARKERS = [b'MALIE_NAME', b'_ms_message', b'g_index', struct.pack('<I', 2147483666), 'マリア'.encode('utf-16-le'), '守矢'.encode('utf-16-le'), 'ヴァンパイア'.encode('utf-16-le'), 'オメガ'.encode('utf-16-le'), '刑一'.encode('utf-16-le'), '源馬'.encode('utf-16-le')]

def has_marker(b):
    hits = [m for m in MARKERS if m in b[:6000000]]
    return (hits, b[:8].hex())

def try_inflate(raw, off, wbits, tag, src):
    try:
        o = zlib.decompressobj(wbits)
        out = o.decompress(raw[off:], 60000000)
        if len(out) > 20000:
            hits, hh = has_marker(out)
            print(f"  *** {tag} src={src} off={off} -> {len(out):,}B head={hh} markers={[h.decode('utf-16-le', 'replace') if m[:1] != b'M' and m[:1] != b'g' and (m[:1] != b'_') and (m[0] != 0) else repr(m) for m in hits]}")
            return out
    except Exception:
        pass
    return None
hdr = {b'x\x01': 15, b'x\x9c': 15, b'x\xda': 15, b'x^': 15}
count = collections.Counter()
found = 0
for sig, wb in hdr.items():
    s0 = 0
    while True:
        p = d.find(sig, s0)
        if p < 0:
            break
        s0 = p + 1
        count[sig.decode('latin1')] += 1
        r = try_inflate(d, p, wb, 'zlib', hex(p))
        if r is not None:
            found += 1
print('zlib header counts:', dict(count), 'successful:', found)
s0 = 0
g = 0
while True:
    p = d.find(b'\x1f\x8b', s0)
    if p < 0:
        break
    s0 = p + 1
    g += 1
    try_inflate(d, p, 47, 'gzip', hex(p))
print('gzip headers:', g)
res = d[805976:805976 + 4648610]
KEY = _ptp_config.bytes_value('key_f3d4f31327')
print('=== XOR-with-key then inflate over res head ===')
for ks in range(0, len(KEY)):
    x = bytes((c ^ KEY[(i + ks) % len(KEY)] for i, c in enumerate(res[:1000000])))
    for off in range(0, 8):
        for wb, nm in ((15, 'zlib'), (-15, 'raw')):
            try:
                o = zlib.decompressobj(wb)
                out = o.decompress(x[off:], 40000000)
                if len(out) > 20000:
                    hits, hh = has_marker(out)
                    print(f'  XORshift{ks} {nm} off{off} -> {len(out):,}B {hh} {hits}')
            except Exception:
                pass
print('done')
