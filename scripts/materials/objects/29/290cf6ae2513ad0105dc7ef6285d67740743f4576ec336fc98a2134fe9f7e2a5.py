raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, struct
sys.path.insert(0, _ptp_config.value('input_16a5c99cac'))
from malie_dec import read_decrypt
EXE = _ptp_config.value('input_4c3752e8ca')
d = open(EXE, 'rb').read()
MARK = [b'LIBP', b'LIBU', b'MALIE', b'g_index', b'MALIE_NAME', b'_ms_message', struct.pack('<I', 2147483666), b'PK\x03\x04', b'\x89PNG']
MARK2 = ['マリア'.encode('utf-16-le'), '守矢'.encode('utf-16-le'), 'ヴァンパイア'.encode('utf-16-le')]
regions = {'EXEC@0xc4c58': (805976, 200000), '.data9@0x20f000': (2158592, 200000), '.text@0x1000': (4096, 200000), 'hdr@0': (0, 4096)}
for tag, (off, ln) in regions.items():
    blob = d[off:off + ln]
    for k in range(20):
        try:
            dec = read_decrypt(blob, k)
        except Exception as e:
            continue
        hits = [m for m in MARK if m in dec]
        hits += [m for m in MARK2 if m in dec]
        z = [i for i in range(len(dec) - 1) if dec[i] == 120 and dec[i + 1] in (1, 156, 218, 94)]
        if hits or z:
            print(f'  {tag} key={k}: marks={hits} zlib@{z[:5]}')
    print(f'{tag} scanned')
print('done')
