"""在 XCI 内 Program NCA 的 romfs 段里做魔数扫描（不落盘）。

用法: python tools/B_scan_romfs.py <x.xci> <pat1,pat2,...> [--start 0xf30000] [--len 全部]
偏移以 romfs 段起点为 0 输出。
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import switch_nca as S
import xci_romfs as B
CH = 64 << 20

def main():
    path = sys.argv[1]
    pats = [p.encode() for p in sys.argv[2].split(',')]
    keys = S.load_keys(B.KEYSET)
    _p, ents = B.open_xci(path)
    name, (off, size) = max(((n, v) for n, v in ents.items() if n.endswith('.nca')), key=lambda x: x[1][1])
    n = B.Nca(path, off, size, keys)
    total = n.secs[1][1] - n.secs[1][0] - n.lv5
    start = 0
    if '--start' in sys.argv:
        start = int(sys.argv[sys.argv.index('--start') + 1], 0)
    if '--len' in sys.argv:
        total = int(sys.argv[sys.argv.index('--len') + 1], 0)
    print('[i] romfs base=0x%x size=0x%x' % (n.romfs, total))
    pos = start
    hits = {p: [] for p in pats}
    while pos < total:
        ln = min(CH, total - pos)
        d = n.read(pos, ln)
        for p in pats:
            i = d.find(p)
            while i >= 0:
                hits[p].append(pos + i)
                i = d.find(p, i + 1)
        pos += ln
    for p in pats:
        print('%-20s %d hits' % (p.decode(errors='replace'), len(hits[p])))
        for h in hits[p][:20]:
            print('   0x%x' % h)
if __name__ == '__main__':
    main()
