"""穷举 (key 槽 × ctr 基准 × romfs 起点) 找 romfs 头（v[0]==0x50）。"""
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
ctrs = {'sec(0x141)': n.hdr[1857:1865], 'zero': b'\x00' * 8}

def rd(key, ctr_hi, base_abs, ln, low0=0):
    a = base_abs
    ctr = ctr_hi + (low0 + a // 16 & (1 << 64) - 1).to_bytes(8, 'big')
    pad = a % 16
    n.f.seek(a - pad)
    raw = n.f.read(ln + pad)
    c = AES.new(key, AES.MODE_CTR, counter=Counter.new(128, initial_value=int.from_bytes(ctr, 'big')))
    return c.decrypt(raw)[pad:pad + ln]
for ki in range(4):
    for cn, ch in ctrs.items():
        for base in bases:
            abs_off = n.sec_off + base
            for low0 in (0,):
                try:
                    d = rd(n.ka[ki], ch, abs_off, 80, low0)
                except Exception as e:
                    continue
                v = struct.unpack('<10Q', d)
                if v[0] == 80 and 0 < v[4] < 67108864:
                    print('HIT key=%d ctr=%s base=0x%x  dm=0x%x/0x%x fm=0x%x/0x%x' % (ki, cn, base, v[3], v[4], v[7], v[8]))
                    print('   ', d.hex())
