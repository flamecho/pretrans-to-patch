"""D 组：AesCtrEx 段（enc=3）计数器方案探测（用 ROM0 魔数自证）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, struct, os
sys.path.insert(0, 'tools')
import nca_stream_romfs as T
from Crypto.Cipher import AES
from Crypto.Util import Counter
P = sys.argv[1]
NCA = sys.argv[2] if len(sys.argv) > 2 else None
keys = T.SN.load_keys('_sw/prod_fixed.keys')
ents = T.parse_pfs0(T.Src(P))
tik = [T.Src(P).read_at(o, s) for n, o, s in ents if n.endswith('.tik')][0]
if NCA:
    off = [o for n, o, s in ents if n == NCA][0]
else:
    off = max(((o, s) for n, o, s in ents if n.endswith('.nca')), key=lambda t: t[1])[0]
src = T.Src(P, off)
hdr = T.SN.xts_decrypt(bytes.fromhex(keys['header_key'][:32]), bytes.fromhex(keys['header_key'][32:64]), 0, src.read_at(0, 16384))
secs = [(int.from_bytes(hdr[576 + i * 16:580 + i * 16], 'little') * 512, int.from_bytes(hdr[580 + i * 16:584 + i * 16], 'little') * 512) for i in range(4)]
sid = 1
lv = [struct.unpack_from('<QQI', hdr, 1024 + sid * 512 + 24 + i * 24) for i in range(6)]
doff = lv[5][0]
ctr8 = int.from_bytes(hdr[1024 + sid * 512 + 320:1024 + sid * 512 + 328], 'big')
st = secs[sid][0]
print('sec%d start=%#x level6=%#x size=%d ctr8=%016x' % (sid, st, doff, lv[5][1], ctr8))
cands = {'zero_abs': (st + doff) // 16, 'p02_abs': 2 << 96 | (st + doff) // 16, 'hdr_abs': ctr8 << 64 | (st + doff) // 16, 'hdr_rel': ctr8 << 64 | doff // 16, 'p02_rel': 2 << 96 | doff // 16}
for kg in range(0, 18):
    name = 'titlekek_%02x' % kg
    if name not in keys:
        continue
    key = AES.new(bytes.fromhex(keys[name]), AES.MODE_ECB).decrypt(tik[384:400])
    for cn, init in cands.items():
        p = AES.new(key, AES.MODE_CTR, counter=Counter.new(128, initial_value=init & (1 << 128) - 1)).decrypt(src.read_at(st + doff, 16))
        if p[:4] in (b'ROM0', b'IVFC'):
            print('HIT kg=%d %s %s %r' % (kg, name, cn, p[:8]))
print('done')
