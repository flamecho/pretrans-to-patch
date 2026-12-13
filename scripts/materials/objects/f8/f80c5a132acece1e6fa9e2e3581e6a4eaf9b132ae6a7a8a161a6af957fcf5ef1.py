raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, collections
sys.path.insert(0, _ptp_config.value('input_08de70e45b'))
from cdar import CDAR
cd = CDAR(_ptp_config.value('input_3ed1264dc8'))

def parse_g1t(b):
    magic = b[0:8]
    fileSize, dataOffset, texCount, unk1, unk2 = struct.unpack_from('<IIIII', b, 8)
    info = []
    unkRegion = struct.unpack_from('<%dI' % texCount, b, 28)
    offs = struct.unpack_from('<%dI' % texCount, b, dataOffset)
    for t in range(texCount):
        eo = dataOffset + offs[t]
        mipUnk, fmt, dim, zero0, swizzle, unk3, unk4, extHdr = b[eo:eo + 8]
        p = eo + 8
        extContent = b''
        if extHdr > 0:
            extSize = struct.unpack_from('<I', b, p)[0]
            extContent = b[p + 4:p + extSize]
            p += extSize
        w = 1 << (dim & 15)
        h = 1 << ((dim & 240) >> 4)
        mip = mipUnk >> 4
        info.append(dict(t=t, eo=eo, fmt=fmt, w=w, h=h, mip=mip, swizzle=swizzle, dataPos=p, unkRegion=unkRegion[t], extHdr=extHdr, extContent=extContent))
    return dict(magic=magic, fileSize=fileSize, dataOffset=dataOffset, texCount=texCount, unk1=unk1, unk2=unk2, info=info)
for eid in [25, 481]:
    raw = cd.raw(eid)
    d = zlib.decompress(raw) if raw[0] == 120 else raw
    if d[:4] != b'GT1G':
        print('entry', eid, 'not GT1G, magic', d[:4])
        continue
    r = parse_g1t(d)
    print('\n==== ENTRY %d : magic=%s texCount=%d (file=%d B) ====' % (eid, r['magic'], r['texCount'], len(d)))
    fmtset = collections.Counter()
    for it in r['info']:
        fmtset[it['fmt']] += 1
    print('format histogram:', dict(fmtset))
    for it in r['info'][:8]:
        datasize = it['w'] * it['h'] * (32 if it['fmt'] in (0, 1) else 8 if it['fmt'] in (8, 18) else 4 if it['fmt'] in (6, 16) else 4)
        print('  tex%d fmt=0x%02x %dx%d mip=%d swizzle=0x%02x dataPos=%d extHdr=%d' % (it['t'], it['fmt'], it['w'], it['h'], it['mip'], it['swizzle'], it['dataPos'], it['extHdr']))
