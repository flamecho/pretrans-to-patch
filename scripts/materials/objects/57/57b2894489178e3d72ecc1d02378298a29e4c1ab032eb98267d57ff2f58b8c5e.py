"""滄海天記 NCA 密钥推导 / 验证工具"""
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys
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

def xts_decrypt(data, key, unit=512, start_sector=0):
    """NCA header XTS解密：tweak = AES_enc(k2, sector_no_big_endian)"""
    k1, k2 = (key[:16], key[16:])
    a1 = AES.new(k1, AES.MODE_ECB)
    a2 = AES.new(k2, AES.MODE_ECB)
    out = bytearray()
    nsec = (len(data) + unit - 1) // unit
    for s in range(nsec):
        sec = data[s * unit:(s + 1) * unit]
        tweak = a2.encrypt((start_sector + s).to_bytes(16, 'big'))
        o = bytearray()
        T = int.from_bytes(tweak, 'little')
        for j in range(0, len(sec), 16):
            blk = sec[j:j + 16]
            if len(blk) < 16:
                blk = blk + b'\x00' * (16 - len(blk))
            tbytes = T.to_bytes(16, 'little')
            pp = bytes((x ^ y for x, y in zip(blk, a1.encrypt(tbytes))))
            pt = a1.decrypt(pp)
            carry = 0
            for i in range(16):
                nv = T >> 8 * i & 255
                nc = nv << 1 | carry
                carry = nc >> 8 & 1
                T = T & ~(255 << 8 * i) | (nc & 255) << 8 * i
            if carry:
                T ^= 135
            o += pt
        out += o[:len(sec)]
    return bytes(out)

def main():
    sk = _ptp_config.value('input_c7f7cfea8e')
    keys = load_keys(sk + '\\prod_clean.keys')
    hkey = keys['header_key']
    nca = open(sk + '\\main.nca', 'rb').read(3072)
    hdr = xts_decrypt(nca, hkey, 512, 0)
    print('magic', hdr[:4])
    if hdr[:4] != b'NCA3':
        print('header decrypt failed')
        return
    key_area = hdr[768:832]
    print('key_area', key_area.hex())
    print('hdr[0x200:0x240]', hdr[512:576].hex())
    for i in range(4):
        e = hdr[576 + i * 16:576 + i * 16 + 16]
        print('sec%d' % i, e.hex())
    tik = open(sk + '\\game.tik', 'rb').read()
    tk_block = tik[384:400]
    print('tik tk_block', tk_block.hex())
    for rev in range(16):
        name = 'titlekek_%02x' % rev
        if name not in keys:
            continue
        kek = keys[name]
        tk = AES.new(kek, AES.MODE_ECB).decrypt(tk_block)
        ka_key = AES.new(tk, AES.MODE_ECB).decrypt(key_area[:16])
        print('rev %02x tk=%s ka=%s' % (rev, tk.hex(), ka_key.hex()))
if __name__ == '__main__':
    main()
