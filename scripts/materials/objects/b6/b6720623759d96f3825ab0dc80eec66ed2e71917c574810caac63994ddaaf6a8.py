# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""
ツンデレ★Ｓ乙女 (PC / 美蕾「Madoka GScript」) 全文本提取器 —— 本项目定稿
用法: python tsundere_extract.py <ツンデレ★Ｓ乙女.sce> <out.txt>
说明见 <caller-supplied output>
"""
import sys, re, os
import numpy as np
MUL = 1103515245
ADD = 12345
SEED = 2438157481
MASK = 4294967295

def lcg_table():
    t = []
    s = SEED
    for _ in range(256):
        t.append(s)
        s = s * MUL + ADD & MASK
    return b''.join((int(x).to_bytes(4, 'little') for x in t))
TB = lcg_table()
ORDER = [67 + 23 * (i - 1) & 1023 for i in range(1, 1024)]

def decrypt_block(raw):
    """fillB(0x44c7bb) 0x30001 路径: chain(un-scatter+prefix-XOR) → 256×dword 表异或。seed=0 基准。"""
    w = bytearray(1024)
    pref = 0
    for i, idx in enumerate(ORDER, 1):
        pref ^= raw[idx]
        w[i] = pref ^ TB[i]
    w[0] = TB[0]
    return w
S1 = [65, 66, 117, 118, 64, 99, 94, 159, 72, 73]
_sds = np.arange(256, dtype=np.int32)
_r81 = 129 ^ _sds
_r82 = 130 ^ _sds
_lead = np.array([v for v in range(136, 160)] + [v for v in range(224, 235)], dtype=np.int32)

def score_block(blk):
    pair = blk[:-1].astype(np.int32) << 8 | blk[1:].astype(np.int32)
    H = np.bincount(pair, minlength=65536).reshape(256, 256)
    BH = np.bincount(blk, minlength=256).astype(np.float64)
    pun = np.zeros(256, np.int32)
    for s in S1:
        pun += H[_r81, _sds ^ s]
    hira = np.zeros(256, np.int32)
    for t in range(160, 242):
        hira += H[_r82, _sds ^ t]
    kanji = BH[_lead ^ _sds[:, None]].sum(axis=1)
    topfrac = BH[_sds[:, None] ^ np.arange(256)].max(axis=1) / 1024.0
    sc = 8 * pun + 2 * hira + 0.5 * kanji - np.where(topfrac > 0.3, 800, 0)
    k = int(sc.argmax())
    return (k, int(sc[k]))
NAME1 = b'\x05\x80\x80\x80\xd3\xbf'
NAME2 = b'\x05\x80\x80\x80\xd3\xc0'

def clean(s):
    s = s.replace(NAME1, '月城'.encode('cp932')).replace(NAME2, 'いおり'.encode('cp932'))
    try:
        t = s.decode('cp932')
    except:
        return None
    t = re.sub('\\x10(.*?)\\x11.*?\\x12', '\\1', t)
    t = t.replace('\x08', '')
    t = re.sub('[\\x00-\\x1f]', '', t)
    return t

def extract(path, out):
    data = open(path, 'rb').read()
    assert data[:4] == b'CRPT'
    pay = data[32:]
    NB = len(pay) // 1024
    blocks = np.frombuffer(pay[:NB * 1024], dtype=np.uint8).reshape(NB, 1024)
    keep = np.zeros(NB, dtype=bool)
    dec = [None] * NB
    for bi in range(NB):
        base = decrypt_block(bytes(blocks[bi]))
        k, sc = score_block(np.frombuffer(base, dtype=np.uint8))
        dec[bi] = (k, sc, bytes((c ^ k for c in base)))
        if sc >= 150:
            keep[bi] = True
    for bi in range(NB):
        if keep[bi]:
            for j in (bi - 1, bi + 1):
                if 0 <= j < NB:
                    keep[j] = True
    stream = bytearray()
    for bi in range(NB):
        if keep[bi]:
            stream += dec[bi][2]
    lines = []
    ctrl = set()
    for s in bytes(stream).split(b'\x00'):
        if len(s) < 2:
            continue
        t = clean(s)
        if t is None:
            continue
        j = sum((1 for ch in t if 12352 <= ord(ch) <= 40959 or ch in '、。「」『』…―'))
        if j < 1 or j < len(t) * 0.4:
            continue
        for ch in t:
            if ord(ch) < 32:
                ctrl.add(hex(ord(ch)))
        lines.append(t)
    with open(out, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('blocks:', NB, 'lines:', len(lines), 'chars:', sum((len(l) for l in lines)), 'leftover ctrl:', ctrl)
if __name__ == '__main__':
    extract(sys.argv[1], sys.argv[2])
