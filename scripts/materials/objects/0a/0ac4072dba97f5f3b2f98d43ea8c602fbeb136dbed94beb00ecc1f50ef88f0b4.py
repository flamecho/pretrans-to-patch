"""用語→解説 配对表搜索"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, zlib, re, os
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
PAIRS = [(1, 305), (2, 464), (22, 181), (48, 92), (210, 153), (224, 157), (268, 169), (279, 502), (282, 274), (381, 221), (386, 137)]

def main():
    base = os.path.dirname(os.path.abspath(__file__))
    targets = []
    targets.append(('u16 (305,464)', struct.pack('<HH', 305, 464)))
    targets.append(('u16 (304,463)', struct.pack('<HH', 304, 463)))
    targets.append(('u16 (306,465)', struct.pack('<HH', 306, 465)))
    targets.append(('u16 (92,96)', struct.pack('<HH', 92, 96)))
    targets.append(('u16 (181,?)', None))
    targets.append(('u32 (305,464)', struct.pack('<II', 305, 464)))
    for name in ['romfs/DATA_ORG.BIN']:
        if not os.path.exists(name):
            print('missing', name)
            continue
        c = CDAR(name)
        print(f'==== {name} ({c.count} entries)')
        for tn, pat in targets:
            if pat is None:
                continue
            for i in range(c.count):
                try:
                    d = c.data(i)
                except Exception:
                    continue
                if d[:4] == b'GT1G' or len(d) > 5000000:
                    continue
                k = d.find(pat)
                if k >= 0:
                    print(f'   [{tn}] e{i} @{hex(k)}: ctx={d[max(0, k - 16):k + 24].hex()}')
if __name__ == '__main__':
    main()
