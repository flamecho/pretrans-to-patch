# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""[PC-JP]あすか！～僕ら星灯高校野球団～ 全文本提取器 (Madoka GScript / CRPT)"""
import sys, re, numpy as np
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
MACRO_SUR = b'\x05\x80\x80\x80\xd1\x90'
MACRO_GIV = b'\x05\x80\x80\x80\xd1\x91'
SUB_SUR = '空谷'.encode('cp932')
SUB_GIV = 'あすか'.encode('cp932')

def clean(s):
    s = s.replace(MACRO_SUR, SUB_SUR).replace(MACRO_GIV, SUB_GIV)
    try:
        t = s.decode('cp932')
    except:
        return None
    t = re.sub('\\x10(.*?)\\x11.*?\\x12', '\\1', t)
    t = t.replace('\x08', '')
    t = re.sub('[\\x00-\\x1f]', '', t)
    return t

def decrypt_full(path):
    data = open(path, 'rb').read()
    assert data[:4] == b'CRPT'
    pay = data[32:]
    NB = len(pay) // 1024
    blocks = np.frombuffer(pay[:NB * 1024], dtype=np.uint8).reshape(NB, 1024)
    out = bytearray()
    for bi in range(NB):
        base = np.frombuffer(decrypt_block(bytes(blocks[bi])), dtype=np.uint8)
        k, sc = score_block(base)
        out += bytes((c ^ k for c in base))
    return bytes(out)
EXCLUDE_SUBSTR = ['CV[:：]', 'ルート設定が異常', 'SEF_', '廃止され', '工事中', '行き止まり', 'プレイ情報', 'セーブデータ', '破損', '初期状態', '終了します。よろしいですか', 'をプレイしていただき', 'このソフトの実行には', '画面サイズ', '色数', 'ＭＳ ゴシック', 'ＭＳゴシック', 'ウィンドウ', 'クイック設定', 'ハードウェア', '※一部のグラフィック', '今すぐ有効にしますか', '支障をきたす', '打ち込んでください', 'お手数をおかけ', '名前が入力されていません', '名前に使用できない記号', '名前を入力', 'タイトル名を編集', 'スキップしますか', 'スキップできます', 'Microsoft Office', 'お客様のPC', 'SetCharCount', 'SetMaxCharCount', '存在しないキャラクターID', 'キャラ表示位置の指定が', 'が存在しません', 'ルール画像', 'test_']
EXCLUDE_EXACT = {'空谷', 'あすか', 'あすか！'}
EXC = [re.compile(p) for p in EXCLUDE_SUBSTR]

def is_system(t):
    if t in EXCLUDE_EXACT:
        return True
    return any((p.search(t) for p in EXC))

def bag(path):
    data = open(path, 'rb').read()
    assert data[:4] == b'CRPT'
    pay = data[32:]
    NB = len(pay) // 1024
    blocks = np.frombuffer(pay[:NB * 1024], dtype=np.uint8).reshape(NB, 1024)
    keep = np.zeros(NB, dtype=bool)
    dec = [None] * NB
    for bi in range(NB):
        base = np.frombuffer(decrypt_block(bytes(blocks[bi])), dtype=np.uint8)
        k, sc = score_block(base)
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
    for s in bytes(stream).split(b'\x00'):
        if len(s) < 2:
            continue
        t = clean(s)
        if t is None:
            continue
        jp = sum((1 for ch in t if 12352 <= ord(ch) <= 40959 or ch in '、。「」『』…―・'))
        if jp < 1 or jp < len(t) * 0.3:
            continue
        if is_system(t):
            continue
        lines.append(t)
    return lines
if __name__ == '__main__':
    SCE = sys.argv[1]
    OUT = sys.argv[2]
    lines = bag(SCE)
    with open(OUT, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('lines:', len(lines))
    has_k = sum((1 for l in lines if '「' in l or '」' in l))
    print('with 「」:', has_k, ' without:', len(lines) - has_k)
