"""Sullyland Nursery Rhyme —— STCM2L 剧本文本提取器

输出规范（用户既定）：
  * 一次点击 = 一行；同一消息内的分行片段合并为一行
  * 保留原文日文，不翻译
  * 不输出说话人名前缀
  * `#Name[1]` -> 主角名（アマネ）
  * 选项与正文一起按序输出

引擎：Idea Factory STCM2L（Switch）。字符串字段 [u32 L][UTF-8][NUL pad]，
L = align4(utf8len + 1)。字段描述符 = [0x40000000][字段id][?][seq][16][0][?][1]：
  id 0x139 = 台词文本；0x183/0x184 = 说话人名；其余 = 立绘/背景/标记。
同一消息内的文本片段 seq 连续（+1）；出现间隔即新消息。
选项：紧跟 `sureNN` 标记的短文本（节点式记录）。
"""
import struct
import re
import os
import glob
import sys
import io
A4 = lambda n: n + 3 & ~3
K_TEXT = 313
K_NAME = 387
K_NAME2 = 388
K_SURE = 385
HEROINE = {'1': 'アマネ'}
RE_JP = re.compile('[\\u3040-\\u309f\\u30a0-\\u30ff\\u4e00-\\u9fff\\u3005\\u3006]')
RE_NAME_OK = re.compile('^[\\u3040-\\u309f\\u30a0-\\u30ff\\u4e00-\\u9fff\\uff10-\\uff19\\uff1f\\uff01\\u3000]+$')
RE_INLINE_NAME = re.compile('#Name\\[(\\d+)\\]')
RE_SURE = re.compile(b'sure\\d+\\x00')

def scan(path):
    d = open(path, 'rb').read()
    n = len(d)
    out = []
    i = 0
    while i < n - 8:
        L = struct.unpack_from('<I', d, i)[0]
        if 4 <= L <= 65536 and L % 4 == 0 and (i + 4 + L <= n):
            raw = d[i + 4:i + 4 + L]
            t = raw.rstrip(b'\x00')
            if t:
                try:
                    s = t.decode('utf-8')
                except Exception:
                    s = None
                if s and all((ord(c) >= 32 for c in s)) and (A4(len(t) + 1) == L):
                    h8 = struct.unpack_from('<8I', d, i - 32) if i >= 32 else None
                    node = None
                    if i >= 24:
                        h = struct.unpack_from('<6I', d, i - 24)
                        if h[0] == 1 and h[1] == 4 and (h[3] == 0) and (h[5] == 1):
                            node = h[2]
                    out.append((i, L, s, h8, node))
        i += 4
    return (out, d)

def extract(path):
    recs, d = scan(path)
    sures = [m.start() for m in RE_SURE.finditer(d)]
    import bisect

    def near_sure(off):
        j = bisect.bisect_left(sures, off)
        return j < len(sures) and sures[j] - off <= 96
    lines = []
    cur = []
    cur_seq = None

    def flush():
        if cur:
            t = ''.join(cur).strip()
            if t:
                lines.append(t)
            cur.clear()
    for i, L, s, h8, node in recs:
        arec = bool(h8) and h8[0] == 1073741824
        kind = h8[1] if arec else None
        seq = h8[3] if arec else None
        if kind in (K_NAME, K_NAME2):
            flush()
            cur_seq = None
            continue
        if kind == K_SURE:
            flush()
            cur_seq = None
            continue
        if kind == K_TEXT:
            if not RE_JP.search(s):
                continue
            if cur and seq is not None and (cur_seq is not None) and (seq == cur_seq + 1):
                pass
            else:
                flush()
            cur.append(s)
            cur_seq = seq
            continue
        if near_sure(i) and RE_JP.search(s) and (len(s) <= 60):
            flush()
            lines.append(s.strip())
            cur_seq = None
            continue
    flush()
    return lines

def main():
    src = sys.argv[1]
    files = [src] if os.path.isfile(src) else sorted(glob.glob(os.path.join(src, '*.DAT')))
    all_lines = []
    for f in files:
        all_lines.extend(extract(f))
    out = re.sub('#Name\\[(\\d+)\\]', lambda m: HEROINE.get(m.group(1), m.group(0)), '\n'.join(all_lines))
    lines = [ln.strip() for ln in out.split('\n')]
    lines = [ln for ln in lines if ln]
    with io.open(sys.argv[2], 'w', encoding='utf-8-sig', newline='\n') as fh:
        for ln in lines:
            fh.write(ln + '\n')
    print('files=%d lines=%d -> %s' % (len(files), len(lines), sys.argv[2]))
if __name__ == '__main__':
    main()
