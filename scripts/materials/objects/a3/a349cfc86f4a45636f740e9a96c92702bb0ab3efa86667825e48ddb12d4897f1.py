raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import zlib
EXE = _ptp_config.value('input_4f6b0ecb8c')
d = open(EXE, 'rb').read()
MARK = [b'MALIE_NAME', b'_ms_message', b'g_index', (struct_i := b'')]
import struct
MARKS = [b'MALIE_NAME', b'_ms_message', b'g_index', struct.pack('<I', 2147483666), 'マリア'.encode('utf-16-le'), '守矢'.encode('utf-16-le'), 'ヴァンパイア'.encode('utf-16-le')]

def probe(base, span, tag):
    hits = 0
    for off in range(base, base + span):
        try:
            out = zlib.decompress(d[off:off + 3000000], -15, 1 << 16)
            if len(out) >= 4096:
                try:
                    full = zlib.decompress(d[off:off + 12000000], -15)
                except Exception:
                    full = out
                marks = [m for m in MARKS if m in full[:6000000]]
                print(f'  *** {tag} rawoff={off:#x} ({off}) partial={len(out)} full={len(full)} head={out[:8].hex()} marks={marks}')
                print('      text sample:', full[:200])
                hits += 1
                if hits > 5:
                    return
        except Exception:
            pass
    print(f'  {tag}: no raw-deflate stream (scanned {span})')
probe(805976 - 2048, 20480, 'EXEC')
probe(802816, 8192, 'RsrcDir')
probe(2158592, 24576, '.data9')
probe(7733248, 16384, 'preICON')
print('done')
