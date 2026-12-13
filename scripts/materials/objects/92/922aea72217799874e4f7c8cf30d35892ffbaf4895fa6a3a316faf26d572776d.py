"""STCM2L (猛獣たちとお姫様 Switch) 文本探测提取"""
import struct, re, sys

def a4(n):
    return n + 3 & ~3
RE_JP = re.compile('[\\u3040-\\u309f\\u30a0-\\u30ff]')
RE_KANJI = re.compile('[\\u4e00-\\u9fff]')
RE_DIALOG = re.compile('[「」『』（）]')

def scan(path):
    d = open(path, 'rb').read()
    n = len(d)
    recs = []
    i = 0
    while i < n - 8:
        L = struct.unpack_from('<I', d, i)[0]
        if 4 <= L <= 16384 and L % 4 == 0 and (i + 4 + L <= n):
            raw = d[i + 4:i + 4 + L]
            t = raw.rstrip(b'\x00')
            if t and len(raw) - len(t) < 4 and (a4(len(t)) == L):
                try:
                    s = t.decode('utf-8')
                except Exception:
                    s = None
                if s and all((ord(c) >= 32 for c in s)):
                    recs.append((i, L, s))
        i += 4
    return recs
if __name__ == '__main__':
    recs = scan(sys.argv[1])
    body = []
    for o, L, s in recs:
        if RE_JP.search(s) or RE_DIALOG.search(s) or (RE_KANJI.search(s) and len(s) >= 3):
            if re.match('^(位置＿|特殊|ＦＭＭＳ|love_|LOVE_|MPup|SPup|flg_)', s):
                continue
            if s in ('フレーム', '色変化判定', 'チャプタージャンプ', 'ノーマルエンド', 'モフモフ判定'):
                continue
            body.append((o, L, s))
    for o, L, s in body:
        print(hex(o), L, repr(s))
