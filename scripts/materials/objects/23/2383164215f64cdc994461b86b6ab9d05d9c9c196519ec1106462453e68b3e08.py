raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
body = open(_ptp_config.value('input_593b8b01fd'), 'rb').read()
nbits = body[0] >> 3
pos = (5 + 4 * nbits + 7) // 8 + 4
end = len(body)
tags = []
while pos < end:
    cl = struct.unpack('<H', body[pos:pos + 2])[0]
    code = cl >> 6
    ln = cl & 63
    pos += 2
    if ln == 63:
        ln = struct.unpack('<I', body[pos:pos + 4])[0]
        pos += 4
    tags.append((code, pos, ln))
    pos += ln
    if code == 0:
        break
code, p, ln = [t for t in tags if t[0] == 48][0]
b = body[p:p + ln]
print('len', ln, b[:40].hex())
cid = struct.unpack('<H', b[0:2])[0]
flags = b[2]
nl = b[4]
name = b[5:5 + nl]
print(cid, hex(flags), nl, name)
i = 5 + nl
ng = struct.unpack('<H', b[i:i + 2])[0]
i += 2
print('ng', ng, 'i', i)
wideoff = flags & 16
offs = []
for _ in range(ng):
    offs.append(struct.unpack('<I' if wideoff else '<H', b[i:i + (4 if wideoff else 2)])[0])
    i += 4 if wideoff else 2
ct = struct.unpack('<H', b[i:i + 2])[0]
i += 2
print('ct_off', ct, 'base', i, 'total', ln, 'offs[0:8]', offs[:8])
for cand in (i + ct, ct + 2 + nl + 2 + 2 * ng, ct):
    print(cand, b[cand:cand + 40].hex())
