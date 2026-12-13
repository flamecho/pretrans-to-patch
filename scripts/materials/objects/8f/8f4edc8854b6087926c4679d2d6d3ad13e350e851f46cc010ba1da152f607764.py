"""
裏語薄桜鬼 (PSP / Zerodiv 自研引擎) 剧本提取器 v14
================================================================
【2026-10-03 重大修正 —— 由解包数据实证, 推翻此前三条规则】

  用 out1/event/tutorial.dat 做 ground truth (该文件 header = count + count×u32 偏移表,
  数据区 78% 为明文) 得到铁证:
    `82 71 82 51` 解出 「Ｒ２」, 且全部平假名均为 `82 9F..F1` (の423/す351/ま286)。

  ✗ 废除 R2「0x82 + [0x40..0x91] 是字库重绘槽 → 假名 0x82(b+0x60)」
      —— 该区间实为标准 cp932 全角数字/字母 (０-９=824F-8258, Ａ-Ｚ=8260-8279)。
         原来的"重绘槽"是从乱码区以讹传讹得来的假规则。
  ✗ 废除 R3「单字节 [op][B] 插入假名」
      —— tutorial.dat 里孤立 0xA0..0xDF 字节仅 235 次且分布完全平坦 (の=7 ぇ=6 ぃ=5),
         是随机指令字节而非假名。
  ✓ 唯一编码 = **纯 Shift-JIS (cp932)**。

【文本与指令的关系】
  event.enc 内 = 「文本串(纯 cp932)」 与 「变长指令字节」 交替。
  例 (e173):
    81 75 8d 95 82 b8 ... 81 76   = 「黒ずくめの衣装の妙な男、か……」
    31 4c 05 6c 0d 01 75 05 00 00 7c 08 6c 01 2a 0c 01 00 0e   ← 17 字节指令
    8d 95 93 53 89 ae 82 cc 82 b2 8e e5 90 6c 82 aa ...          = 黒鉄屋のご主人が…

【判别器: 长串字符白名单】
  实测统计:
    >=8 字的串      : 33035 字符 / 仅 1672 个不同字 (top2000 覆盖 100%) ← 真实日文 Zipf
    ==2 字的串      : 45964 字符 / 4359 个不同字, 其中 2946 个字
                      (煖 酋 驍 謔 娼 躓 錯 綜 ≠ 把 惠 恝 ポ 憔 …) 在长串中从未出现
  → 以「长串字符集」+「独立干净文件字符集」为白名单, 可剔除指令字节碰巧解出的伪字。

输出: UTF-8 BOM / LF / 一次点击一行 / 保留日文原文 / 不加说话人前缀
"""
import struct, sys, os, io, collections
LEAD = lambda c: 129 <= c <= 159 or 224 <= c <= 252
TRAIL = lambda c: 64 <= c <= 126 or 128 <= c <= 252

def dec2(d, i):
    """严格 cp932 双字节解码; 返回字符或 None"""
    if i + 1 >= len(d):
        return None
    a, b = (d[i], d[i + 1])
    if not LEAD(a) or not TRAIL(b):
        return None
    try:
        c = bytes([a, b]).decode('cp932')
        return c if c else None
    except Exception:
        return None
CLEAN_FILES = ('event/tutorial.dat', 'text/TextData.bin', 'text/TextDataEx.bin', 'table.enc', 'book.dat', 'defNpc.dat', 'defParty.dat', 'termItem.dat', 'termCategory.dat', 'staffList.dat', 'npc_album.dat', 'RTMParts.dat', 'startDebugInfo.txt')

def clean_runs(d, minlen):
    """贪心切出所有 >=minlen 字的连续 cp932 串"""
    out = []
    n = len(d)
    i = 0
    while i < n - 1:
        if dec2(d, i):
            j = i
            s = []
            while j < n - 1:
                c = dec2(d, j)
                if not c:
                    break
                s.append(c)
                j += 2
            if len(s) >= minlen:
                out.append((i, j, ''.join(s)))
            i = j if j > i else i + 1
        else:
            i += 1
    return out

def whitelist(base, ents, minlong=8, verbose=True):
    """字符白名单 = event.enc 长串(>=minlong) ∪ 独立干净文件的长串(>=4)"""
    wl = collections.Counter()
    for e in ents:
        for st, en, t in clean_runs(e, minlong):
            wl.update(t)
    for fn in CLEAN_FILES:
        p = os.path.join(base, fn)
        if not os.path.exists(p):
            continue
        d = open(p, 'rb').read()
        for st, en, t in clean_runs(d, 4):
            wl.update(t)
    if verbose:
        print('  白名单 %d 字 (来自 event.enc 长串 + %d 个独立文件)' % (len(wl), sum((1 for f in CLEAN_FILES if os.path.exists(os.path.join(base, f))))))
    return wl

def entries(base):
    d = open(os.path.join(base, 'event.enc'), 'rb').read()
    cnt = struct.unpack('<I', d[0:4])[0]
    out = []
    for i in range(cnt):
        o = 16 + i * 12
        a, b, c = struct.unpack('<III', d[o:o + 12])
        size = a & 2147483647
        if size >= 24:
            out.append(d[c:c + size])
    return out

def runs_of(d, wl):
    """
    返回 [(start, end, text)]。伪字(白名单外)不进 text, 但会成为 run 边界。
    这样指令区里"碰巧"解出的假汉字不会污染文本。
    """
    out = []
    n = len(d)
    i = 0
    while i < n - 1:
        c = dec2(d, i)
        if c and (c in wl or c.isascii()):
            j = i
            s = []
            while j < n - 1:
                c2 = dec2(d, j)
                if not c2 or not (c2 in wl or c2.isascii()):
                    break
                s.append(c2)
                j += 2
            if s:
                out.append((i, j, ''.join(s)))
            i = j if j > i else i + 1
        else:
            i += 1
    return out

def split_lines(d, runs, maxgap):
    """把同一段(两次点击之间)的所有 run 合并成一行"""
    lines = []
    cur = ''
    prev = None
    for st, en, t in runs:
        if prev is not None and st - prev >= maxgap:
            if cur:
                lines.append(cur)
            cur = ''
        cur += t
        prev = en
    if cur:
        lines.append(cur)
    return lines

def extract(base, maxgap=40, minlong=8, verbose=True):
    ents = entries(base)
    wl = whitelist(base, ents, minlong, verbose)
    lines = []
    for e in ents:
        rs = runs_of(e, wl)
        for t in split_lines(e, rs, maxgap):
            t = t.strip()
            if len(t) < 2:
                continue
            if not any((12352 <= ord(c) <= 12543 or 19968 <= ord(c) <= 40959 for c in t)):
                continue
            lines.append(t)
    return lines

def main(base, outpath, maxgap=40, minlong=8):
    lines = extract(base, maxgap, minlong)
    with io.open(outpath, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('%s -> %d 行 / %d 字' % (outpath, len(lines), sum((len(x) for x in lines))))
    return lines
if __name__ == '__main__':
    base = sys.argv[1]
    outp = sys.argv[2]
    mg = int(sys.argv[3]) if len(sys.argv) > 3 else 40
    ml = int(sys.argv[4]) if len(sys.argv) > 4 else 8
    L = main(base, outp, mg, ml)
    print('--- 抽样 ---')
    for t in L[200:230]:
        print('  ', t)
