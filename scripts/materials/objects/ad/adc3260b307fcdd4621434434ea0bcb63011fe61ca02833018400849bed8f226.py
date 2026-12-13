"""打印 SJIS 双字节字符表（去空洞）指定下标区间的字符，并给出对应 cell / 码下标。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys
tbl = []
for lead in range(129, 253):
    for trail in range(64, 253):
        b = bytes([lead, trail])
        try:
            s = b.decode('cp932')
        except Exception:
            continue
        if len(s) == 1:
            tbl.append((lead, trail, s))
a = int(sys.argv[1])
b = int(sys.argv[2])
for k in range(a, b + 1):
    if k >= len(tbl):
        break
    l, t, s = tbl[k]
    i = k - 80
    cell = k + 52
    print('list%4d  %02X%02X  %s   gameidx=%d(0x%02X%02X)  cell=%d  r%dc%d' % (k, l, t, s, i, 129 + i // 256, i % 256, cell, cell // 64, cell % 64))
