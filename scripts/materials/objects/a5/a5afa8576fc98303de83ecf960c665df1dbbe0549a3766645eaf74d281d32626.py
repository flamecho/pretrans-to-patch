"""原始字节 + 全 kaek 表 × 槽 × ctr 变体，找 romfs 头 v[0]==0x50。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import os
import struct
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import switch_nca as S
import xci_romfs as B
from Crypto.Cipher import AES
from Crypto.Util import Counter
path = sys.argv[1]
keys = S.load_keys(B.KEYSET)
_p, ents = B.open_xci(path)
name, (off, size) = max(((n, v) for n, v in ents.items() if n.endswith('.nca')), key=lambda x: x[1][1])
n = B.Nca(path, off, size, keys)
lv = [struct.unpack_from('<QQII', n.hdr, 1560 + 24 * i) for i in range(6)]
bases = [0] + [x[0] for x in lv]
n.f.seek(n.sec_off)
print('RAW sec1 head:', n.f.read(64).hex())
kaels = [k for k in keys if k.startswith('key_area_key_application_')]
ctrv = {'141': n.hdr[1857:1865], '140': n.hdr[1856:1864], 'rizero': b'\x00' * 8, '143': n.hdr[1859:1867]}
found = 0
for kn in kaels:
    kaek = bytes.fromhex(keys[kn])
    for slot in range(4):
        key = AES.new(kaek, AES.MODE_ECB).decrypt(n.hdr[768 + slot * 16:784 + slot * 16])
        for cn, hi in ctrv.items():
            for base in bases:
                for lowmode in ('abs', 'sec'):
                    abs_off = n.sec_off + base
                    low = abs_off // 16 if lowmode == 'abs' else base // 16
                    bit = int.from_bytes(hi, 'big') << 64 | low & (1 << 64) - 1
                    pad = abs_off % 16
                    n.f.seek(abs_off - pad)
                    raw = n.f.read(80 + pad)
                    d = AES.new(key, AES.MODE_CTR, counter=Counter.new(128, initial_value=bit)).decrypt(raw)[pad:pad + 80]
                    v = struct.unpack('<10Q', d)
                    if v[0] == 80 and 0 < v[4] < 134217728:
                        print('HIT %s slot=%d ctr=%s base=0x%x low=%s dm=0x%x/0x%x fm=0x%x/0x%x' % (kn, slot, cn, base, lowmode, v[3], v[4], v[7], v[8]))
                        found += 1
print('found', found, 'kaels', kaels)
