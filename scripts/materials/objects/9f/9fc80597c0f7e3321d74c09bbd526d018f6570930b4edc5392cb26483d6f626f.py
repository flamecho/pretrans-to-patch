raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, zlib, os, collections, json
d = open('_src_enkelt/iso/PSP_GAME/USRDIR/DATA.PAK', 'rb').read()
pos = []
i = 0
while True:
    j = d.find(b'PK\x03\x04', i)
    if j < 0:
        break
    pos.append(j)
    i = j + 4
os.makedirs(_ptp_config.value('input_ebbcd59589'), exist_ok=True)
nscd = 0
tags = collections.Counter()
for j in pos:
    nl = struct.unpack_from('<H', d, j + 26)[0]
    el = struct.unpack_from('<H', d, j + 28)[0]
    nm = d[j + 30:j + 30 + nl].decode('latin1')
    meth, = struct.unpack_from('<H', d, j + 8)
    cs, us = struct.unpack_from('<II', d, j + 18)
    p = j + 30 + nl + el
    try:
        out = zlib.decompressobj(-15).decompress(d[p:p + cs])
    except:
        continue
    if out[:4] != b'DAT ':
        continue
    cnt = struct.unpack_from('<I', out, 4)[0]
    off = 8
    for k in range(cnt):
        if off + 40 > len(out):
            break
        s = out[off:off + 32].split(b'\x00')[0].decode('latin1')
        sz, o = struct.unpack_from('<II', out, off + 32)
        off += 40
        if s.upper().endswith('.SCD'):
            open(_ptp_config.value('input_247865c945') + s, 'wb').write(out[o:o + sz])
            nscd += 1
print('scd', nscd)
for f in os.listdir(_ptp_config.value('input_ebbcd59589')):
    b = open(_ptp_config.value('input_247865c945') + f, 'rb').read()
    o = 0
    while o + 4 <= len(b):
        t, sz = struct.unpack_from('<HH', b, o)
        if sz < 4 or o + sz > len(b):
            break
        tags[t] += 1
        o += sz
print(tags.most_common(20))
