"""标准 XTS 解密 + sector 编码变体探测"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from Crypto.Cipher import AES

def load_keys(path):
    ks = {}
    for ln in open(path, encoding='utf-8', errors='replace'):
        ln = ln.strip()
        if not ln or '=' not in ln:
            continue
        k, v = ln.split('=', 1)
        ks[k.strip()] = bytes.fromhex(v.strip())
    return ks

def mul_alpha(T):
    carry = 0
    res = 0
    for i in range(16):
        nv = T >> 8 * i & 255
        nc = nv << 1 | carry
        carry = nc >> 8 & 1
        res |= (nc & 255) << 8 * i
    if carry:
        res ^= 135
    return res

def xts_dec(data, key, unit, sector_bytes, little):
    k1, k2 = (key[:16], key[16:])
    a1 = AES.new(k1, AES.MODE_ECB)
    a2 = AES.new(k2, AES.MODE_ECB)
    out = bytearray()
    nsec = (len(data) + unit - 1) // unit
    for s in range(nsec):
        sec = data[s * unit:(s + 1) * unit]
        sb = s.to_bytes(sector_bytes, 'little' if little else 'big').rjust(16, b'\x00')
        T = int.from_bytes(a2.encrypt(sb), 'little')
        o = bytearray()
        for j in range(0, len(sec), 16):
            blk = sec[j:j + 16]
            if len(blk) < 16:
                blk = blk + b'\x00' * (16 - len(blk))
            tb = T.to_bytes(16, 'little')
            x = bytes((a ^ b for a, b in zip(blk, tb)))
            o += bytes((a ^ b for a, b in zip(a1.decrypt(x), tb)))
            T = mul_alpha(T)
        out += o[:len(sec)]
    return bytes(out)
sk = _ptp_config.value('input_2c73f71f18')
keys = load_keys(sk + '\\prod_clean.keys')
hkey = keys['header_key']
nca = open(sk + '\\main.nca', 'rb').read(1024)
hit = False
for little in (False, True):
    for sb in (16, 8, 4):
        hdr = xts_dec(nca, hkey, 512, sb, little)
        ok = hdr[:4] == b'NCA3'
        print('little=%s sb=%d magic=%r %s' % (little, sb, hdr[:4], 'OK' if ok else ''))
        if ok:
            hit = True
            print('keyarea', hdr[768:832].hex())
            print('sec table', hdr[576:640].hex())
if not hit:
    print('no hit')
