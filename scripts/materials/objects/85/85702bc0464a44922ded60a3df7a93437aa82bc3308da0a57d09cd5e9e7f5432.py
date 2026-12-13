"""粗略列出 CAST 成员的 Pascal 名（tSAC 块内前 80B 扫描）"""
import sys, re

def names(path, limit=400):
    d = open(path, 'rb').read()
    out = []
    for m in re.finditer(b'tSAC', d):
        i = m.start()
        seg = d[i + 8:i + 90]
        for j in range(len(seg) - 2):
            n = seg[j]
            if 2 <= n <= 40 and j + 1 + n <= len(seg):
                s = seg[j + 1:j + 1 + n]
                try:
                    t = s.decode('cp932')
                except Exception:
                    continue
                if all((32 <= ord(c) < 127 or 12288 <= ord(c) <= 40959 or 65281 <= ord(c) <= 65376 for c in t)):
                    out.append(t)
                    break
    return out
if __name__ == '__main__':
    ns = names(sys.argv[1])
    print(len(ns))
    seen = []
    for n in ns:
        if n not in seen:
            seen.append(n)
    print(' | '.join(seen[:limit]))
