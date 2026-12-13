"""
金色のコルダ (PSP, ULJM-05107 系) 剧本文本提取器
================================================================
容器 : PSP_GAME/USRDIR/CDVDAR.DAR  = Koei CDAR v2 (见 cdar_extract.py)
剧本 : PSP_GAME/USRDIR/event/EVEF*.DAT 自定义字节码

编码 : 汉字 = cp932 双字节; 假名/标点 = 单字节半角片假名 0xA1-0xDF
       (半角假名实际渲染为平假名, 如 ｿﾉ -> その; ｰ -> ー; ｡ -> 。)
文本段 : `20 <len>` / `25 <len>` + len 字节 (自定界)
码流 :
   `5d 00 00` 行内换行
   `5d 02 00` / `5d 01 00` / `5d 03 00`  文本框结束 (= 一次点击结束)
   `5d 04 00` 文本框开始
   `5d 05 00` / `5d 1a 00` / ...  文本框设置命令
   `5d XX 00` (其余)  行内插入运行期变量 -> 输出为 〓
内联占位符 : 0xA0 (单字节) = 运行期插入文本 -> 输出为 〓

输出 : 一次点击(一个文本框) = 一行; 行内换行合并; UTF-8-BOM + 纯 LF
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import os, sys, glob
import corda_text as ct
OP2 = {93, 91, 35, 70, 69}
OP3 = {126}
OP1 = (set(range(0, 64)) | {64, 92, 127}) - OP2 - OP3
LINE_END = {0}
BOX_END = {1, 2, 3}
BOX_BEGIN = {4}
BOX_SETUP = {5, 8, 26, 20, 23, 17, 45}
INSERT_CODES = {9, 10, 11, 12, 13, 14, 27, 28, 29, 30, 31, 32, 34, 35, 36, 37, 40, 41, 42, 44, 46, 47, 48, 49}
PH = '〓'

def is_text(b):
    return 64 <= b <= 126 or 128 <= b <= 252

def walk(data):
    ev = []
    i, n = (0, len(data))
    while i < n:
        b = data[i]
        if b in (32, 37):
            ln = data[i + 1]
            seg = data[i + 2:i + 2 + ln]
            if len(seg) == ln and ln > 0 and all((is_text(x) for x in seg)):
                ev.append(('TXT', seg, i))
                i += 2 + ln
                continue
        if b == 93 and i + 2 < n and (data[i + 2] == 0):
            ev.append(('TERM', data[i + 1], i))
            i += 3
            continue
        if b in OP2:
            i += 3
            continue
        if b in OP3:
            i += 4
            continue
        if b in OP1:
            i += 2
            continue
        i += 1
    return ev

def decode(seg):
    """混合编码 -> str; 0xA0 -> 〓"""
    out = []
    i = 0
    while i < len(seg):
        c = seg[i]
        if 129 <= c <= 159 or 224 <= c <= 252:
            out.append(seg[i:i + 2].decode('cp932', errors='replace'))
            i += 2
        elif c == 160:
            out.append(PH)
            i += 1
        elif c in ct.HW:
            out.append(ct.HW[c])
            i += 1
        elif 32 <= c < 127:
            out.append(chr(c))
            i += 1
        else:
            i += 1
    return ''.join(out)

def parse_boxes(data):
    """-> list of (offset, text) : 一次点击 = 一项"""
    boxes, lines, line = ([], [], [])
    box_start = 0

    def flush_line():
        nonlocal line
        if line:
            lines.append(''.join(line))
            line = []

    def flush_box():
        nonlocal lines
        flush_line()
        if lines:
            boxes.append((box_start, ''.join(lines)))
        lines = []
    for e in walk(data):
        if e[0] == 'TXT':
            line.append(decode(e[1]))
        else:
            v = e[1]
            if v in LINE_END:
                flush_line()
            elif v in BOX_END:
                flush_box()
            elif v in BOX_BEGIN:
                flush_box()
                box_start = e[2]
            elif v in INSERT_CODES:
                if line:
                    line.append(PH)
            else:
                pass
    flush_box()
    return boxes

def main():
    srcdir, outp = (sys.argv[1], sys.argv[2])
    only = sys.argv[3] if len(sys.argv) > 3 else None
    if only:
        files = [os.path.join(srcdir, only)]
    else:
        files = sorted(glob.glob(os.path.join(srcdir, '*.DAT')), key=lambda p: os.path.basename(p))
    out, total = ([], 0)
    for p in files:
        if not os.path.exists(p) or os.path.getsize(p) == 0:
            continue
        for off, t in parse_boxes(open(p, 'rb').read()):
            out.append(t)
            total += 1
    with open(outp, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(out) + '\n')
    print(f'{len(files)} files, {total} lines -> {outp}')
if __name__ == '__main__':
    main()
