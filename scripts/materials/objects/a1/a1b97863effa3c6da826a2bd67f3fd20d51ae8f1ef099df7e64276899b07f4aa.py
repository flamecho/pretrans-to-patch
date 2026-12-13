"""ひめひび NS 补丁：解密 NCA 指定 section（含 0x200 前缀），供 BKTR 解析 / hactool 作 base 用。

用法: python project-himehibi/nca_sec.py <nca> <secno> <out.bin> <tik-enc-titlekey-hex>
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools'))
import switch_nca as N
nca, secno, out, enc_tk = (sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4])
keys = N.load_keys('_sw/prod_fixed.keys')
f = open(nca, 'rb')
hdr = N.xts_decrypt(bytes.fromhex(keys['header_key'][:32]), bytes.fromhex(keys['header_key'][32:64]), 0, f.read(4608))
assert hdr[512:516] == b'NCA3', hdr[512:516]
keygen = hdr[518]
ka = hdr[768:832]
tk = N.AES.new(bytes.fromhex(keys['titlekek_%02x' % keygen]), N.AES.MODE_ECB).decrypt(bytes.fromhex(enc_tk))
kak = bytes.fromhex(keys['key_area_key_application_%02x' % (keygen - 1)])
sec_keys = []
for i in range(4):
    blk = ka[i * 16:i * 16 + 16]
    k = tk if i == 2 else kak
    sec_keys.append(N.AES.new(k, N.AES.MODE_ECB).decrypt(blk))
keyidx = 2 if secno == 0 else 3
key = sec_keys[keyidx]
e = hdr[576 + secno * 16:576 + secno * 16 + 16]
sec_off = int.from_bytes(e[0:4], 'little') * 512
sec_end = int.from_bytes(e[4:8], 'little') * 512
fh = hdr[1024 + secno * 512:1024 + secno * 512 + 512]
ctr = fh[40:56]
base_low8 = int.from_bytes(ctr[8:16], 'big')
size = sec_end - sec_off
print('[i] sec%d off=0x%x size=0x%x magic=%s keyidx=%d' % (secno, sec_off, size, fh[32:36], keyidx))
step = 1 << 25
pos = 0
with open(out, 'wb') as o:
    while pos < size:
        n = min(step, size - pos)
        f.seek(sec_off + pos)
        o.write(N.ctr_decrypt(key, ctr, base_low8, pos, f.read(n)))
        pos += n
print('[+] wrote', out, size)
