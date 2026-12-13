# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Madoka GScript (CRPT) scenario text extractor — engine: 美蕾/MP2.
Decryption (un-scatter + prefix-XOR + LCG table + per-block key recovery) is
ENGINE-LEVEL and reused from the reference tool. Game-specific items below are
empirically derived for THIS work (夢をもう一度＋幸福の風) — NOT copied from other games.
Usage: python madoka_gscript_extract.py <game.sce> <out.txt>
"""
import sys, re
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
    pun = sum((H[_r81, _sds ^ s] for s in S1), np.zeros(256, np.int32))
    hira = sum((H[_r82, _sds ^ t] for t in range(160, 242)), np.zeros(256, np.int32))
    kanji = BH[_lead ^ _sds[:, None]].sum(axis=1)
    tf = BH[_sds[:, None] ^ np.arange(256)].max(axis=1) / 1024.0
    sc = 8 * pun + 2 * hira + 0.5 * kanji - np.where(tf > 0.3, 800, 0)
    return int(sc.argmax())
NAME_MAP = {b'\x05\x80\x80\x80\xc1\xee': b'@@N1@@', b'\x05\x80\x80\x80\xc1\xed': b'@@N2@@'}
NAME_SHOW = {'@@N1@@': '瞳', '@@N2@@': '佐々木'}
FURIGANA = re.compile(b'\\x10(.*?)\\x11.*?\\x12', re.S)
CMD_HEAD = re.compile('^[A-Za-z][A-Za-z0-9_]*\\s*[!:！]')
DEBUG_SUB = ('データベースが開けませんでした', 'のシナリオはまだ存在しない', 'ループしています', 'とばして次にいく', 'シーン名 ', 'チャプター番号 ')
_HWK = {'｡': '。', '｢': '「', '｣': '」', '､': '、', '･': '・', 'ｦ': 'を', 'ｧ': 'ゃ', 'ｨ': 'ぃ', 'ｩ': 'ゅ', 'ｪ': 'ぇ', 'ｫ': 'ょ', 'ｬ': 'ゃ', 'ｭ': 'ゅ', 'ｮ': 'ょ', 'ｯ': 'っ', 'ｰ': 'ー', 'ｱ': 'あ', 'ｲ': 'い', 'ｳ': 'う', 'ｴ': 'え', 'ｵ': 'お', 'ｶ': 'か', 'ｷ': 'き', 'ｸ': 'く', 'ｹ': 'け', 'ｺ': 'こ', 'ｻ': 'さ', 'ｼ': 'し', 'ｽ': 'す', 'ｾ': 'せ', 'ｿ': 'そ', 'ﾀ': 'た', 'ﾁ': 'ち', 'ﾂ': 'つ', 'ﾃ': 'て', 'ﾄ': 'と', 'ﾅ': 'な', 'ﾆ': 'に', 'ﾇ': 'ぬ', 'ﾈ': 'ね', 'ﾉ': 'の', 'ﾊ': 'は', 'ﾋ': 'ひ', 'ﾌ': 'ふ', 'ﾍ': 'へ', 'ﾎ': 'ほ', 'ﾏ': 'ま', 'ﾐ': 'み', 'ﾑ': 'む', 'ﾒ': 'め', 'ﾓ': 'も', 'ﾔ': 'や', 'ﾕ': 'ゆ', 'ﾖ': 'よ', 'ﾗ': 'ら', 'ﾘ': 'り', 'ﾙ': 'る', 'ﾚ': 'れ', 'ﾛ': 'ろ', 'ﾜ': 'わ', 'ﾝ': 'ん'}
_VOICE = {'か': 'が', 'き': 'ぎ', 'く': 'ぐ', 'け': 'げ', 'こ': 'ご', 'さ': 'ざ', 'し': 'じ', 'す': 'ず', 'せ': 'ぜ', 'そ': 'ぞ', 'た': 'だ', 'ち': 'ぢ', 'つ': 'づ', 'て': 'で', 'と': 'ど', 'う': 'ゔ', 'は': 'ば', 'ひ': 'び', 'ふ': 'ぶ', 'へ': 'べ', 'ほ': 'ぼ', 'や': 'ゃ', 'ゆ': 'ゅ', 'よ': 'ょ'}
_HVOICE = {'は': 'ぱ', 'ひ': 'ぴ', 'ふ': 'ぷ', 'へ': 'ぺ', 'ほ': 'ぽ'}

def hwk_to_hira(t):
    out = []
    for ch in t:
        if ch == 'ﾞ':
            if out and out[-1] in _VOICE:
                out[-1] = _VOICE[out[-1]]
        elif ch == 'ﾟ':
            if out and out[-1] in _HVOICE:
                out[-1] = _HVOICE[out[-1]]
        elif ch in _HWK:
            out.append(_HWK[ch])
        else:
            out.append(ch)
    return ''.join(out)

def clean_bytes(s):
    s = FURIGANA.sub(b'\\1', s)
    for k, v in NAME_MAP.items():
        s = s.replace(k, v)
    s = s.replace(b'\x08', b'')
    s = re.sub(b'[\\x00-\\x1f]', b'', s)
    return s

def is_dialogue(raw):
    """L0/L1 gate. A segment is real dialogue if it contains kana (hiragana/katakana)
    OR a plausible kanji sentence (>=3 kanji + punctuation). Noise heuristics (dominance/
    run) are intentionally NOT applied to kana-bearing lines: this game stores hiragana as
    halfwidth-katakana and legitimately repeats kana (ふふふ, ククク, 死ね死ね) and trails lines
    with ellipsis (私達は……), so the old dominance/run rules were dropping real sentences.
    Mis-keyed garbage is excluded by:
      (a) never-present chars in real dialogue (enclosed 0x3200-32FF, CJK Ext-A 0x3400-4DBF);
      (b) a stray-kana-drowned-in-kanji guard (kj>=4 and kj>hk*3);
      (c) for kanji-only lines, a single-kanji-dominance guard (>0.5 of kanji = garbage repeat).
    """
    try:
        t = raw.decode('cp932')
    except:
        return None
    if '�' in t:
        return None
    if CMD_HEAD.match(t):
        return None
    if any((d in t for d in DEBUG_SUB)):
        return None
    t = ''.join((c for c in t if not 57344 <= ord(c) <= 63743))
    L = len(t)
    if L == 0:
        return None
    if any((12800 <= ord(ch) <= 13055 or 13312 <= ord(ch) <= 19903 for ch in t)):
        return None
    from collections import Counter
    hk = sum((1 for ch in t if 12352 <= ord(ch) <= 12543))
    kj = sum((1 for ch in t if 19968 <= ord(ch) <= 40959))
    punct = sum((1 for ch in t if ch in '。、！？（）「」『』…―ー：・！'))
    hwk = sum((1 for ch in t if 65377 <= ord(ch) <= 65439))
    if hk >= 1:
        if kj >= 4 and kj > hk * 3:
            return None
        return hwk_to_hira(t)
    if kj >= 3 and punct >= 1:
        cc = Counter((ch for ch in t if 19968 <= ord(ch) <= 40959))
        if cc and cc.most_common(1)[0][1] / kj > 0.5:
            return None
        return hwk_to_hira(t)
    if hwk >= 2 and kj == 0:
        return hwk_to_hira(t)
    return None

def extract(path, out):
    data = open(path, 'rb').read()
    assert data[:4] == b'CRPT', data[:4]
    pay = data[32:]
    NB = len(pay) // 1024
    blocks = np.frombuffer(pay[:NB * 1024], dtype=np.uint8).reshape(NB, 1024)
    keep = np.ones(NB, dtype=bool)
    dec = [None] * NB
    for bi in range(NB):
        base = decrypt_block(bytes(blocks[bi]))
        k = score_block(np.frombuffer(base, dtype=np.uint8))
        dec[bi] = (k, bytes((c ^ k for c in base)))
    lines = []
    ctrl = set()
    n_name = 0
    for bi in range(NB):
        if not keep[bi]:
            continue
        stream = dec[bi][1]
        for seg in stream.split(b'\x00'):
            if len(seg) < 2:
                continue
            cl = clean_bytes(seg)
            if not cl:
                continue
            t = is_dialogue(cl)
            if t is None:
                continue
            n_name += t.count('@@N1@@') + t.count('@@N2@@')
            t = t.replace('@@N1@@', NAME_SHOW['@@N1@@']).replace('@@N2@@', NAME_SHOW['@@N2@@'])
            for ch in t:
                if ord(ch) < 32:
                    ctrl.add(hex(ord(ch)))
            lines.append(t)
    with open(out, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('blocks', NB, 'lines', len(lines), 'name-tokens', n_name, 'leftover-ctrl', ctrl)
if __name__ == '__main__':
    extract(sys.argv[1], sys.argv[2])
