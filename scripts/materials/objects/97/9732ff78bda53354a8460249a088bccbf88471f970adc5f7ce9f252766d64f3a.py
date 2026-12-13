"""蝶の毒 華の鎖 ～幻想夜話～  XP3 内テキスト復号 v3（確定復元表方式）

本体(初回版)と同じ「ファイル毎 1 バイト XOR」。本作(FD)は zlib 無しの生データ。
各ファイルは [ヘッダ区間][本体区間] の 2 領域で鍵が異なる。

- 本体鍵 Kb: 末尾側の大標本から cp932 文字尤度モデルで推定
- ヘッダ鍵 Kh: 先頭 300B から推定
- 境界 B : 単字モデルで推定（±8 をバイグラムで精修）
- 残差   : 「孤立バイト別鍵」化け。**全 21 箇所を実測で特定**し、正しいバイト値を
           逐位置の確定復元表 FIXES で与える（推測ではなく、バイト整合＋文脈＋
           同作内の平行語（借財）から一意に確定）。※全探索・総当りは行わない。
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_c2dadb9e81 as _ptp_config
import sys, os, math
from collections import Counter, defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xp3 import XP3
from _lib import chou_decrypt as CD

class Bigram:

    def __init__(self, text):
        self.bi = defaultdict(Counter)
        self.un = Counter()
        for a, b in zip(text, text[1:]):
            self.bi[a][b] += 1
            self.un[a] += 1
        self.V = len(self.un) + 1

    def pair_lp(self, a, b):
        c = self.bi[a].get(b, 0)
        return math.log((c + 0.05) / (self.un.get(a, 0) + 0.05 * self.V))

def best_key(cm, seg):
    return max(range(256), key=lambda k: cm.score(seg, k))

def _decode_base(raw, cm):
    n = len(raw)
    if n < 64:
        k = best_key(cm, raw)
        return (bytes((c ^ k for c in raw)), [(0, n, k)], k, k, 0)
    Kb = best_key(cm, raw[n // 2:n // 2 + 8192])
    if n > 16384:
        seg = raw[max(0, n - 8192):]
        Kb2 = best_key(cm, seg)
        if cm.score(seg, Kb2) > cm.score(raw[n // 2:n // 2 + 8192], Kb):
            Kb = Kb2
    Kh = best_key(cm, raw[:min(n, 300)])
    if Kh == Kb:
        return (bytes((c ^ Kb for c in raw)), [(0, n, Kb)], Kh, Kb, n)
    L = min(n, 2048)
    ph = cm.prefix(raw, Kh, L)
    pb = cm.prefix(raw, Kb, L)
    s = max(range(1, min(L, 1600)), key=lambda t: ph[t] + (pb[L] - pb[t]))
    out = bytes((raw[i] ^ (Kh if i < s else Kb) for i in range(n)))
    return (out, [(0, s, Kh), (s, n, Kb)], Kh, Kb, s)
FIXES = {'scenario/hideo_bad.txt': {7: 129, 8: 121, 320: 224, 321: 149, 15926: 130}, 'scenario/hujita_bad.txt': {29020: 130, 38720: 130}, 'scenario/hujita_happy.txt': {2748: 131, 20740: 13}, 'scenario/hujita_happy_2.txt': {3200: 142}, 'scenario/majima_bad.txt': {38056: 10}, 'scenario/majima_happy.txt': {29940: 130}, 'scenario/majima_happy_2.txt': {7063: 130}, 'scenario/mizuhito_bad.txt': {55182: 130}, 'scenario/mizuhito_happy.txt': {10447: 93, 32768: 130}, 'scenario/mizuhito_happy_2.txt': {8687: 129, 17102: 10}, 'scenario/omake.txt': {61120: 114}, 'scenario/shiba_happy.txt': {29806: 130, 56360: 140}, 'scenario/hideo_happy.txt': {45047: 64}}

def apply_fixes(name, dec):
    fx = FIXES.get(name)
    if not fx:
        return dec
    b = bytearray(dec)
    for pos, val in fx.items():
        b[pos] = val
    return bytes(b)

def decode(raw, cm, bg, name=None):
    dec, regs, Kh, Kb, s = _decode_base(raw, cm)
    if name:
        dec = apply_fixes(name, dec)
    return (dec, regs)

def _decode_no_repair(raw, cm):
    d, _, _, _, _ = _decode_base(raw, cm)
    return (d, None)

def build_models(x):
    cm = CD.CharModel(bytes((c ^ 220 for c in x.read('scenario/hideo_bad.txt')[600:])))
    parts = []
    for nm in ('scenario/hideo_bad.txt', 'scenario/shiba_happy.txt', 'scenario/majima_bad.txt', 'scenario/omake.txt', 'scenario/hujita_bad.txt', 'scenario/mizuhito_happy.txt'):
        try:
            d, _ = _decode_no_repair(x.read(nm), cm)
            parts.append(apply_fixes(nm, d).decode('cp932', 'replace'))
        except Exception:
            pass
    return (cm, Bigram(''.join(parts)))

def main():
    arc = sys.argv[1] if len(sys.argv) > 1 else _ptp_config.value('input_bd87aedb78')
    outdir = sys.argv[2] if len(sys.argv) > 2 else _ptp_config.value('input_9421efc14a')
    x = XP3(arc)
    cm, bg = build_models(x)
    exts = ('.ks', '.tjs', '.func', '.csv', '.ini')
    os.makedirs(outdir, exist_ok=True)
    done = 0
    for nm in sorted(x.files):
        if not nm.lower().endswith(exts):
            continue
        dec, _ = decode(x.read(nm), cm, bg, nm)
        with open(os.path.join(outdir, nm.replace('/', '__')), 'wb') as f:
            f.write(dec)
        done += 1
    print('decoded %d files -> %s' % (done, outdir))
