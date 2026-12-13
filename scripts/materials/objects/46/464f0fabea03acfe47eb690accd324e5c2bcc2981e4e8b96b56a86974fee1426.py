"""
裏語薄桜鬼 (PSP) 提取器 v10
v9 + "00 00 强分隔" (由 hex dump 实证: 字符串终止符)
用法: python final_v10.py out1 _t.txt [maxgap]
"""
import struct, sys, os, io
from final_v9 import tokenize, build_tokens, support_set, is_bad_char
TERM = '。．！？!?…―）」』】'

def build_lines(e, sup, maxgap=14):
    runs = build_tokens(tokenize(e))
    lines = []
    cur = ''
    prev_end = None
    for st, en, txt in runs:
        if prev_end is not None:
            gapbytes = e[prev_end:st]
            hard = b'\x00\x00' in gapbytes
        else:
            hard = False
        gap = st - prev_end if prev_end is not None else 0
        prev_end = en
        if not cur:
            cur = txt
            continue
        new = hard or gap >= maxgap or len(cur) >= 30 or (cur[-1] in TERM and len(cur) >= 5)
        if new:
            lines.append(cur)
            cur = txt
        else:
            cur += txt
    if cur:
        lines.append(cur)
    out = []
    for t in lines:
        t = t.strip()
        if len(t) < 2:
            continue
        jp = sum((1 for c in t if 12352 <= ord(c) <= 12543 or 19968 <= ord(c) <= 40959))
        if jp < 1:
            continue
        if any((not (c in sup or c.isascii() or 12288 <= ord(c) <= 12351) for c in t)):
            continue
        out.append(t)
    return out

def main(base, outpath, maxgap=14):
    sup = support_set(base)
    d = open(os.path.join(base, 'event.enc'), 'rb').read()
    cnt = struct.unpack('<I', d[0:4])[0]
    lines = []
    for i in range(cnt):
        o = 16 + i * 12
        a, b, c = struct.unpack('<III', d[o:o + 12])
        size = a & 2147483647
        if size < 24:
            continue
        e = d[c:c + size]
        lines.extend(build_lines(e, sup, maxgap))
    with io.open(outpath, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('%s -> %d 行 / %d 字' % (outpath, len(lines), sum((len(x) for x in lines))))
    return lines
if __name__ == '__main__':
    mg = int(sys.argv[3]) if len(sys.argv) > 3 else 14
    L = main(sys.argv[1], sys.argv[2], mg)
    print('--- 抽样前25 ---')
    for t in L[:25]:
        print('  ', t)
