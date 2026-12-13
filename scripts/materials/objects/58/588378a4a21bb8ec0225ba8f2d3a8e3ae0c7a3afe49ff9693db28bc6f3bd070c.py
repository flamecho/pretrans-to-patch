"""D 组：用 exefs 段数据层 'PFS0' 魔数锚定 (keygen, CTR 方案)，再套到 romfs 段。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, struct, os
sys.path.insert(0, 'tools')
import nca_stream_romfs as T
from Crypto.Cipher import AES
from Crypto.Util import Counter
P = sys.argv[1]
keys = T.SN.load_keys('_sw/prod_fixed.keys')
with open(P, 'rb') as f:
    magic = f.read(4)
if magic == b'PFS0':
    ents = T.parse_pfs0(T.Src(P))
    tik = [T.Src(P).read_at(o, s) for n, o, s in ents if n.endswith('.tik')]
    tik = tik[0] if tik else None
    cand = [(n, o, s) for n, o, s in ents if n.endswith('.nca')]
else:
    cand = T.parse_xci(P)
    tik = None
cand.sort(key=lambda t: -t[2])
name, off, size = cand[0]
src = T.Src(P, off)
hdr = T.SN.xts_decrypt(bytes.fromhex(keys['header_key'][:32]), bytes.fromhex(keys['header_key'][32:64]), 0, src.read_at(0, 16384))
print('[i]', name, size, 'keygen@206', hdr[518], '@220', hdr[544], 'rights', hdr[560:576].hex())
secs = [(int.from_bytes(hdr[576 + i * 16:580 + i * 16], 'little') * 512, int.from_bytes(hdr[580 + i * 16:584 + i * 16], 'little') * 512) for i in range(4)]
keyset = {}
if tik and any(hdr[560:576]):
    for kg in range(0, 18):
        n = 'titlekek_%02x' % kg
        if n in keys:
            keyset['tik_kg%d' % kg] = AES.new(bytes.fromhex(keys[n]), AES.MODE_ECB).decrypt(tik[384:400])
for i in range(0, 22):
    n = 'key_area_key_application_%02x' % i
    if n in keys:
        keyset['kaek%d' % i] = AES.new(bytes.fromhex(keys[n]), AES.MODE_ECB).decrypt(hdr[768 + 2 * 16:768 + 3 * 16])
hit = []
for kid, key in keyset.items():
    for sid in range(4):
        if secs[sid][1] == 0:
            continue
        st = secs[sid][0]
        b = 1024 + sid * 512
        dlayers = []
        if hdr[b + 8:b + 12] != b'IVFC':
            dlayers.append(int.from_bytes(hdr[b + 32:b + 40], 'little'))
        lv = [struct.unpack_from('<QQI', hdr, b + 24 + i * 24) for i in range(6)]
        dlayers.append(lv[5][0])
        ctr8 = int.from_bytes(hdr[b + 320:b + 328], 'big')
        for dl in dlayers:
            if dl > secs[sid][1]:
                continue
            for mode, init in (('abs', (st + dl) // 16), ('p02', 2 << 96 | (st + dl) // 16), ('hdr', ctr8 << 64 | (st + dl) // 16), ('hdr_abs_rel', ctr8 << 64 | dl // 16), ('p02_rel', 2 << 96 | dl // 16)):
                p = AES.new(key, AES.MODE_CTR, counter=Counter.new(128, initial_value=init & (1 << 128) - 1)).decrypt(src.read_at(st + dl, 16))
                if p[:4] in (b'PFS0', b'ROM0', b'IVFC'):
                    hit.append((kid, sid, hex(dl), mode, p[:4]))
for h in hit:
    print('HIT', h)
if not hit:
    print('no hit')
