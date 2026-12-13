raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import zlib, struct, re
EXE = _ptp_config.value('input_ea1e0f67fa')
d = open(EXE, 'rb').read()
KEY = _ptp_config.bytes_value('key_dc21dc9944')
MARK = [b'MALIE_NAME', b'_ms_message', struct.pack('<I', 2147483666), 'マリア'.encode('utf-16-le'), '守矢'.encode('utf-16-le'), 'ヴァンパイア'.encode('utf-16-le')]
cands = {'EXEC@0xc4c58': d[805976:805976 + 4648610], '.data9@0x20f000': d[2158592:2158592 + 5894144], '.text@0x1000': d[4096:4096 + 798720]}

def test(blob, tag):
    res = []
    for wb, nm in ((15, 'zlib'), (-15, 'raw'), (47, 'gzip')):
        for off in range(0, 20):
            try:
                o = zlib.decompressobj(wb)
                out = o.decompress(blob[off:], 80000000)
                if len(out) > 100000:
                    hits = [m for m in MARK if m in out[:12000000]]
                    res.append((nm, off, len(out), out[:8].hex(), hits))
            except Exception:
                pass
    return res
for tag, blob in cands.items():
    head = blob[:200000]
    print(f'### {tag} len={len(blob)}')
    r = test(blob, tag)
    if r:
        print('  plain:', r)
    found = 0
    for k in range(1, 256):
        for op, fn in (('xor', lambda b: bytes((x ^ k for x in b))), ('add', lambda b: bytes((x + k & 255 for x in b))), ('sub', lambda b: bytes((x - k & 255 for x in b)))):
            t = fn(blob[:64])
            for off in range(0, 6):
                if t[off] == 120 and t[off + 1] in (1, 156, 218, 94):
                    tb = fn(blob[:2000000])
                    rr = test(tb, tag)
                    if rr:
                        print(f'  {op} {k} off{off}:', rr)
                        found += 1
    print('  single-byte hits:', found)
    for phase in range(16):
        for op in ('xor', 'add'):

            def f(b):
                out = bytearray(len(b))
                for i, x in enumerate(b):
                    kk = KEY[(i + phase) % 16]
                    out[i] = x ^ kk if op == 'xor' else x + kk & 255
                return bytes(out)
            tb = f(blob[:2000000])
            rr = test(tb, tag)
            if rr:
                print(f'  key16 {op} phase{phase}:', rr)
    print('  done')
print('ALL DONE')
