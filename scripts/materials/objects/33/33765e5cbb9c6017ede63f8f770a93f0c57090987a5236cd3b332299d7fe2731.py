"""决定性检验: 编码到底是不是 "SJIS 2B + 单字节码" 混合?
方法: 找一整条可读句子, 逐 token 标注 SJIS/码, 看是否合理。
另: 检查 SJIS 解出的假名是否集中在某几个 entry（可能是特例）。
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

def decode_verbose(d):
    i = 0
    out = []
    while i < len(d):
        c = d[i]
        if islead(c) and i + 1 < len(d) and istrail(d[i + 1]):
            try:
                out.append(('T', d[i:i + 2].decode('cp932'), i))
                i += 2
                continue
            except:
                pass
        out.append(('C', c, i))
        i += 1
    return out
for idx in range(min(20, len(ents))):
    kk, C, sz = ents[idx]
    toks = decode_verbose(blob[C:C + sz])
    hira = sum((1 for t, ch, i in toks if t == 'T' and 12353 <= ord(ch) <= 12447))
    kata = sum((1 for t, ch, i in toks if t == 'T' and 12449 <= ord(ch) <= 12543))
    kan = sum((1 for t, ch, i in toks if t == 'T' and 19968 <= ord(ch) <= 40959))
    sym = sum((1 for t, ch, i in toks if t == 'T' and (not (12353 <= ord(ch) <= 12543 or 19968 <= ord(ch) <= 40959))))
    cod = sum((1 for t, ch, i in toks if t == 'C'))
    print('e%-3d sz=%-6d T:%d(平%d 片%d 汉%d 符%d) C:%d' % (idx, sz, hira + kata + kan + sym, hira, kata, kan, sym, cod))
