"""
金色のコルダ (PSP) 剧本/文本提取器
  - 容器 CDVDAR.DAR (Koei CDAR v2)  -> cdar_extract.py
  - 剧本格式 : event/EVEF*.DAT 自定义字节码 + 混合编码内联文本
               汉字 = cp932 双字节; 假名 = 单字节半角片假名(0xA1-0xDF, 实际渲染为平假名)
               文本段 = `20 <len>` / `25 <len>` + len 字节
               行结束 = 5d 00 00 ; 文本窗开始 = 5d 04 00 ; 文本窗结束 = 5d 02 00
  - 输出 : 一次点击(一个文本窗) = 一行, 行内换行合并, UTF-8-BOM + LF

用法:
  python corda_extract.py <event_dir> <out.txt> [--per-file]
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import os, sys, glob
import corda_text as ct
OP2 = {93, 91, 35, 70, 69}
OP3 = {126}
OP1 = (set(range(0, 64)) | {64, 92, 127}) - OP2 - OP3

def is_text(b):
    return 64 <= b <= 126 or 128 <= b <= 252

def walk(data):
    ev = []
    i = 0
    n = len(data)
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
            ev.append(('OP2', b, i))
            i += 3
            continue
        if b in OP3:
            ev.append(('OP3', b, i))
            i += 4
            continue
        if b in OP1:
            ev.append(('OP1', b, i))
            i += 2
            continue
        ev.append(('RAW', b, i))
        i += 1
    return ev

def parse_boxes(data):
    """Return list of (offset, text) : one entry per text window (= one click)."""
    boxes = []
    lines = []
    line = []

    def flush_line():
        nonlocal line
        if line:
            lines.append(''.join(line))
            line = []

    def flush_box(off):
        nonlocal lines
        flush_line()
        if lines:
            boxes.append((off, ''.join(lines)))
        lines = []
    box_start = 0
    for e in walk(data):
        if e[0] == 'TXT':
            line.append(ct.decode(e[1]))
        elif e[0] == 'TERM':
            v = e[1]
            if v == 0:
                flush_line()
            elif v == 2:
                flush_box(box_start)
            elif v == 4:
                flush_box(box_start)
                box_start = e[2]
    flush_box(box_start)
    return boxes

def main():
    srcdir = sys.argv[1]
    outpath = sys.argv[2]
    per_file = '--per-file' in sys.argv
    files = sorted(glob.glob(os.path.join(srcdir, '*.DAT')))
    total = 0
    out = []
    for p in files:
        name = os.path.basename(p)
        if os.path.getsize(p) == 0:
            continue
        data = open(p, 'rb').read()
        boxes = parse_boxes(data)
        if per_file:
            out.append(f'### {name}')
        for off, t in boxes:
            out.append(t)
            total += 1
        if per_file:
            out.append('')
    with open(outpath, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(out) + '\n')
    print(f'{len(files)} files, {total} lines -> {outpath}')
if __name__ == '__main__':
    main()
