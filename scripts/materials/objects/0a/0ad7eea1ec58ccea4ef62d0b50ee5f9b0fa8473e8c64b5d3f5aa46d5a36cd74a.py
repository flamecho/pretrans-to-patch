"""マスケティア (5pb/Otomate PSP) .evb 脚本提取器。
文本以 Shift-JIS 存储，台词命令为 07 18 XX，文本到 0x0A 结束。
用 cp932 解码成败区分"文本字节"与"控制码"。
"""
import glob, os, sys
PROT = 'ダルタニャン'
NAME_CODE = b'\x81$'
ALT_NAME = b'\x81$\x81$'

def decode_segment(seg):
    """把一个 0x0A 分隔的文本段解码为字符串。
    - 合法 cp932 双字节 -> 文本
    - 合法 cp932 单字节 (ASCII / 半角片假名) -> 文本
    - 其余 -> 控制码，记为 ※
    """
    out = []
    i = 0
    n = len(seg)
    while i < n:
        b = seg[i]
        if 129 <= b <= 159 or 224 <= b <= 239:
            if i + 1 < n:
                two = seg[i:i + 2]
                try:
                    ch = two.decode('cp932')
                    out.append(ch)
                    i += 2
                    continue
                except UnicodeDecodeError:
                    pass
            out.append('※')
            i += 1
        elif 161 <= b <= 223:
            try:
                out.append(bytes([b]).decode('cp932'))
            except UnicodeDecodeError:
                out.append('※')
            i += 1
        elif 32 <= b <= 126:
            out.append(chr(b))
            i += 1
        else:
            out.append('※')
            i += 1
    s = ''.join(out)
    return s

def process_evb(data):
    lines = []
    i = 0
    n = len(data)
    while i < n - 2:
        if data[i] == 7 and data[i + 1] == 24:
            j = i + 3
            buf = bytearray()
            while j < n:
                b = data[j]
                if b == 0 or b == 255:
                    break
                buf.append(b)
                j += 1
            for raw in bytes(buf).split(b'\n'):
                s = decode_segment(raw)
                s = s.replace('※', '')
                s = s.replace('＄＄', PROT).replace('＄', PROT)
                s = s.strip()
                if not s:
                    continue
                import re
                if re.search('[\\u3040-\\u30ff\\u4e00-\\u9fff]', s):
                    lines.append(s)
            i = j
        else:
            i += 1
    return lines
if __name__ == '__main__':
    files = sorted(glob.glob('evb/*.evb'))
    if len(sys.argv) > 1:
        files = [sys.argv[1]]
    for fn in files:
        data = open(fn, 'rb').read()
        ls = process_evb(data)
        print('==== %s (%d lines) ====' % (fn, len(ls)))
        for l in ls[:60]:
            print(l)
