"""判定: 文本段 = 连续的 SJIS 2 字节对; 用"段内字符是否像日语"过滤掉 bytecode 假对。
输出所有文本段, 用于检查覆盖率与点击边界。
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, collections, re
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

def isjp(ch):
    o = ord(ch)
    return 12353 <= o <= 12543 or 19968 <= o <= 40959 or o in (12288,) or (12289 <= o <= 12351) or (65281 <= o <= 65376) or (o == 8230) or (o in (8216, 8217, 8220, 8221, 183))

def runs_of_sjis(d):
    """返回 [(start,end,text)] 最长 SJIS 段"""
    res = []
    i = 0
    while i < len(d) - 1:
        if islead(d[i]) and istrail(d[i + 1]):
            j = i
            chars = []
            while j < len(d) - 1 and islead(d[j]) and istrail(d[j + 1]):
                try:
                    ch = d[j:j + 2].decode('cp932')
                except:
                    break
                chars.append(ch)
                j += 2
            res.append((i, j, ''.join(chars)))
            i = max(j, i + 1)
        else:
            i += 1
    return res
tot_text = 0
tot_seg = 0
seglens = collections.Counter()
allsegs = []
for kk, C, sz in ents:
    d = blob[C:C + sz]
    for s, e, t in runs_of_sjis(d):
        jp = sum((1 for ch in t if isjp(ch)))
        if len(t) >= 2 and jp / len(t) >= 0.6:
            allsegs.append((kk, s, e, t))
            tot_text += len(t)
            tot_seg += 1
            seglens[len(t)] += 1
print('文本段数: %d, 总字数: %d, 总字节: %d / %d (%.1f%%)' % (tot_seg, tot_text, tot_text * 2, sum((s for kk, C, s in ents)), 100 * tot_text * 2 / sum((s for kk, C, s in ents))))
print('段长分布 top:', seglens.most_common(15))
print()
print('样例 (entry1, 前 40 段):')
for kk, s, e, t in [x for x in allsegs if x[0] == 1][:40]:
    print('  @%-6d len=%-3d %r' % (s, len(t), t))
