raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import zlib, struct
EXE = _ptp_config.value('input_3bcc3b0491')
d = open(EXE, 'rb').read()
MARK = [b'MALIE_NAME', b'_ms_message', struct.pack('<I', 2147483666), b'g_index', 'マリア'.encode('utf-16-le'), '守矢'.encode('utf-16-le'), 'ヴァンパイア'.encode('utf-16-le'), 'オメガ'.encode('utf-16-le'), '刑一'.encode('utf-16-le')]

def attempt(off, wb, tag):
    try:
        o = zlib.decompressobj(wb)
        out = o.decompress(d[off:off + 8000000], 60000000)
        if len(out) > 500000:
            hits = [m for m in MARK if m in out]
            print(f'  *** {tag} off={off:#x}({off}) wb={wb} -> {len(out):,}B head={out[:12].hex()} marks={hits}')
            return out
    except Exception:
        pass
    return None
regions = [('EXEC', 805976, 16384), ('Rsrc', 802816, 16384), ('.data9', 2158592, 16384), ('data9mid', 5242880, 16384), ('text', 4096, 16384)]
for tag, base, span in regions:
    print(f'### {tag} @ {base:#x}')
    for off in range(base, base + span):
        for wb in (-15, 15, 47):
            if attempt(off, wb, tag):
                break
print('done')
