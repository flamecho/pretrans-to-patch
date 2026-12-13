"""D 组：探测 romfs 段解密（有限组合，非穷举密钥）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys
from Crypto.Cipher import AES
from Crypto.Util import Counter
NCA = sys.argv[1]
f = open(NCA, 'rb')
KEYS = {'k2': bytes.fromhex('97535FA42C45D937F9F8A9987852BB7A'), 'k3': bytes.fromhex('2EF6D80D5AA22B41E6C0A4D7FD80BF26')}
base = 114688
his = {'sec1': 8589934592, 'sec0': 4294967296, 'zero': 0}
los = {'abs': base // 16, 'rel0': 0, 'xci': (385912320 + base) // 16, 'hdr4000': 16384 // 16, 'sym': 114688 // 16}
for kn, k in KEYS.items():
    for hn, hi in his.items():
        for ln, lo in los.items():
            for off in (0, 16384, 32768, 49152, 65536):
                f.seek(base + off)
                d = f.read(96)
                init = (hi << 64 | lo + off // 16) & (1 << 128) - 1
                p = AES.new(k, AES.MODE_CTR, counter=Counter.new(128, initial_value=init)).decrypt(d)
                if b'IVFC' in p or b'ROM0' in p:
                    print('HIT', kn, hn, ln, hex(off), p[:16].hex())
print('done')
