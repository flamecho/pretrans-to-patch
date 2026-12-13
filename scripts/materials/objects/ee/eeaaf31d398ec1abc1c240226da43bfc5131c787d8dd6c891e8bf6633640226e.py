"""D 组：泡沫のユークロニア NCA 段解密参数探测（只试有限组合，不穷举密钥）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, struct
from Crypto.Cipher import AES
from Crypto.Util import Counter
NCA = sys.argv[1]
f = open(NCA, 'rb')
key2 = bytes.fromhex('97535FA42C45D937F9F8A9987852BB7A')
key3 = bytes.fromhex('2EF6D80D5AA22B41E6C0A4D7FD80BF26')

def dec(base, hi, lo, k):
    f.seek(base)
    d = f.read(32)
    init = (hi << 64 | lo) & (1 << 128) - 1
    return AES.new(k, AES.MODE_CTR, counter=Counter.new(128, initial_value=init)).decrypt(d)

def sweep(base, tag):
    cands = [('be_abs', 4294967296, base // 16), ('be_rel0', 4294967296, 0), ('be_hdr', 4294967296, 32768 // 16), ('le_abs', 4294967296, int.from_bytes(struct.pack('<Q', base // 16), 'big')), ('swp', 1, base // 16), ('zero_abs', 0, base // 16), ('zero_rel', 0, 0)]
    for name, hi, lo in cands:
        for kn, k in (('k2', key2), ('k3', key3)):
            p = dec(base, hi, lo, k)
            print(tag, name, kn, p[:4].hex(), p[:4])
sweep(2393194496, 'exefs')
sweep(114688, 'romfs')
