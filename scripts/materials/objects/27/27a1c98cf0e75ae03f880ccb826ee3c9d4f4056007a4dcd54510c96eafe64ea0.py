"""UPD1：Update NCA（BKTR）结构探针 —— 头/段/IVFC/rel/sub + 密钥候选自证。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import os
import struct
import sys
import tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from Crypto.Cipher import AES
from Crypto.Util import Counter
import bktr_romfs as B

def main():
    path = sys.argv[1]
    keys, kp = B.pick_keys(None)
    print('[i] keys', kp)
    ents = B.pfs0_list(path)
    tik = None
    for name, off, size in ents:
        if name.endswith('.tik'):
            dst = os.path.join(tempfile.gettempdir(), '_upd1_' + name)
            with open(path, 'rb') as f:
                f.seek(off)
                open(dst, 'wb').write(f.read(size))
            tik = dst
            print('[i] tik ->', dst, open(dst, 'rb').read()[384:400].hex())
    best = max((e for e in ents if e[0].endswith('.nca') and 'cnmt' not in e[0]), key=lambda e: e[2])
    print('[i] main nca', best)
    n = B.Nca(path, keys, tik, off=best[1])
    print('[i] crypt_type=%d kaek_ind=%#x crypto_type2=%d rights=%s nca_size=%d' % (n.crypt_type, n.kaek_ind, n.crypto_type2, n.rights.hex(), n.nca_size))
    print('[i] secs', [(hex(a), hex(b), b - a) for a, b in n.secs])
    for i in range(4):
        fs = n.fsh[i]
        print('  sec%d fsh: type=%d crypt=%d ivfc=%s lc=%d' % (i, fs[2], fs[4], fs[512:516], struct.unpack_from('<I', fs, 20)[0] if fs[512:516] == b'IVFC' else -1))
        if fs[512:516] == b'IVFC':
            lc = struct.unpack_from('<I', fs, 20)[0]
            for k in range(lc):
                lo, sz, blk = struct.unpack_from('<QQQ', fs, 24 + k * 24)
                print('     lv%d off=%#x size=%#x blk=%#x' % (k, lo, sz, blk))
            relo, relsz, rmg, rver, rnum, _ = struct.unpack_from('<QQIIII', fs, 256)
            subo, subsz, smg, sver, snum, _ = struct.unpack_from('<QQIIII', fs, 288)
            print('     rel off=%#x size=%#x mag=%s n=%d' % (relo, relsz, rmg.to_bytes(4, 'little'), rnum))
            print('     sub off=%#x size=%#x mag=%s n=%d' % (subo, subsz, smg.to_bytes(4, 'little'), snum))
            print('     ctr_hi=%s comp=%s' % (fs[320:328].hex(), struct.unpack_from('<QQ', fs, 376)))
    idx = next((i for i in range(4) if n.fsh[i][4] == 4))
    print('[i] BKTR sec =', idx)
    st, en = n.secs[idx]
    hi = int.from_bytes(n.fsh[idx][320:328], 'little').to_bytes(8, 'big')
    print('[i] hi', hi.hex())
    cands = []
    if n.keys_by_sec.get(idx):
        cands.append(('keys_by_sec', n.keys_by_sec[idx]))
    for j, k in enumerate(n.alt_keys):
        cands.append(('alt%d' % j, k))
    print('[i] 候选密钥 %d 个: %s' % (len(cands), [(c[0], c[1].hex()) for c in cands]))
    for name, key in cands:
        for rel in (0, 64, 9011200, 9011200 - 512, en - st - 4096):
            abs_off = st + rel
            p = n._ctr(key, hi, abs_off, 16)
            print('   %-12s rel=%#x -> %s' % (name, rel, p[:16].hex()))
if __name__ == '__main__':
    main()
