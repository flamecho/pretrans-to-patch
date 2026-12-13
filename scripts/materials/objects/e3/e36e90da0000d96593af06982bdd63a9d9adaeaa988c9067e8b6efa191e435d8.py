"""重新审视: 当前 tokenizer 把多少字节当成 SJIS 明文? 是否过头?
并且: 检验 SJIS 明文的合法性 — 真正的游戏文本应是可读日语; 若解出的"明文"大量是乱码,
说明 SJIS 判定过宽。
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, collections
blob = open('out1/event.enc', 'rb').read()
n = struct.unpack('<I', blob[:4])[0]
ents = []
for k in range(n):
    A, B, C = struct.unpack('<3I', blob[16 + 12 * k:28 + 12 * k])
    sz = A & 2147483647
    if C and 40 <= sz <= len(blob):
        ents.append((k, C, sz))

def islead(c):
    return 129 <= c <= 159 or 224 <= c <= 252

def istrail(c):
    return 64 <= c <= 126 or 128 <= c <= 252
nb = 0
nsjis = 0
ncode = 0
bad = 0
charc = collections.Counter()
for kk, C, sz in ents:
    d = blob[C:C + sz]
    i = 0
    while i < len(d):
        c = d[i]
        nb += 1
        if islead(c) and i + 1 < len(d) and istrail(d[i + 1]):
            try:
                ch = d[i:i + 2].decode('cp932')
                nsjis += 2
                charc[ch] += 1
                i += 2
                nb += 1
                continue
            except:
                bad += 1
        ncode += 1
        i += 1
print('总字节(entry内):', nb, ' SJIS byte:', nsjis, ' code byte:', ncode, ' 非法SJIS:', bad)
print('SJIS 占比: %.1f%%' % (100 * nsjis / nb))
print()
print('明文 top 60 字符:')
for ch, c in charc.most_common(60):
    print('  %r %d' % (ch, c), end='')
print()
katakana = sum((c for ch, c in charc.items() if 12449 <= ord(ch) <= 12543))
halfkana = sum((c for ch, c in charc.items() if 65377 <= ord(ch) <= 65439))
cjk = sum((c for ch, c in charc.items() if 19968 <= ord(ch) <= 40959))
hira = sum((c for ch, c in charc.items() if 12353 <= ord(ch) <= 12447))
sym = sum((c for ch, c in charc.items() if 12288 <= ord(ch) <= 12351 or 65280 <= ord(ch) <= 65376))
print('平假名 %d / 片假名 %d / 半角片假名 %d / 汉字 %d / 符号 %d / 合计 %d' % (hira, katakana, halfkana, cjk, sym, sum(charc.values())))
