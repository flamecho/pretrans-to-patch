# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
def _historical_source_entry():
    """由 ticket 推 NCA 内容密钥（Titlekey crypto），并用 section 0 的 PFS0/IVFC 魔数自证。
用法: python tools/tik_key.py <nca> <tik>
输出: 命中的 titlekek 索引 + 16B 内容密钥（供 hactool --titlekey / NCA_KEY=）
"""
    import sys, struct
    sys.path.insert(0, __file__.rsplit('\\', 1)[0] if '\\' in __file__ else 'tools')
    import switch_nca as SN
    from Crypto.Cipher import AES
    from Crypto.Util import Counter
    nca, tikp = (sys.argv[1], sys.argv[2])
    keys = SN.load_keys(__import__('os').environ.get('PRETRANS_PATH_ADDB3A5241C1', 'caller.keys'))
    f = open(nca, 'rb')
    h = SN.xts_decrypt(bytes.fromhex(keys['header_key'][:32]), bytes.fromhex(keys['header_key'][32:64]), 0, f.read(4608))
    assert h[512:516] == b'NCA3', 'NCA3 magic 失败'
    secs = [(int.from_bytes(h[576 + i * 16:580 + i * 16], 'little') * 512, int.from_bytes(h[580 + i * 16:584 + i * 16], 'little') * 512) for i in range(4)]
    print('[i] mkr=%#x sections=%s' % (h[544], [(hex(a), hex(b)) for a, b in secs if b > a]))
    tik = open(tikp, 'rb').read()
    enc = tik[384:400]
    print('[i] enc titlekey =', enc.hex().upper())
    st, en = secs[0]
    for koff in (32768, 0):
        for r in range(32):
            kk = keys.get('titlekek_%02x' % r)
            if not kk:
                continue
            key = AES.new(bytes.fromhex(kk), AES.MODE_ECB).decrypt(enc)
            iv = 1 << 96 | (st + koff) // 16
            f.seek(st + koff)
            b = f.read(16)
            p = AES.new(key, AES.MODE_CTR, counter=Counter.new(128, initial_value=iv)).decrypt(b)
            if p[:4] in (b'PFS0', b'IVFC', b'HFS0'):
                print('[HIT] titlekek_%02x  off=%#x  key=%s  magic=%s' % (r, koff, key.hex(), p[:4].decode()))
                raise SystemExit(0)
    print('[!] 未命中：可能 KeyGen 超出 keyset 范围或 tik 与 NCA 不匹配')
if __name__ == '__main__':
    import argparse
    _description = 'Historical source reference. Adapt explicit paths, dependencies and output handling before use; original entry is not invoked.'
    argparse.ArgumentParser(description=_description).parse_args()
    raise SystemExit(_description)
