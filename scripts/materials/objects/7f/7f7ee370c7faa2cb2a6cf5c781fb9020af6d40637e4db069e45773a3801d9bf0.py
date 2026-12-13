"""全局搜索映射表：找相邻锚点 (1->305, 2->464) 的字节模式，
以及 (17->37, 22->181) 等。在所有解压条目里找。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, zlib, os, re, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
MANUAL = {1: 305, 2: 464, 17: 37, 22: 181, 48: 92, 210: 153, 224: 157, 268: 169, 277: 33, 279: 502, 282: 274, 381: 221, 386: 137}

def pat_u16(pairs):
    return b''.join((struct.pack('<H', v) for _, v in pairs))

def pat_u32(pairs):
    return b''.join((struct.pack('<I', v) for _, v in pairs))
pairs = [(1, 305), (2, 464)]
pat_vals_u16 = pat_u16(pairs)
pat_vals_u32 = pat_u32(pairs)
pat_pairrec = b''.join((struct.pack('<HH', t, d) for t, d in pairs))
pat_pairrec32 = b''.join((struct.pack('<II', t, d) for t, d in pairs))
print('search patterns:')
print('  u16 vals:', pat_vals_u16.hex())
print('  u32 vals:', pat_vals_u32.hex())
print('  u16 pairs:', pat_pairrec.hex())
print('  u32 pairs:', pat_pairrec32.hex())
c = CDAR('romfs/DATA_ORG.BIN')
pats = {'u16vals': pat_vals_u16, 'u32vals': pat_vals_u32, 'u16pairs': pat_pairrec, 'u32pairs': pat_pairrec32}
found = {k: [] for k in pats}
for i in range(c.count):
    try:
        dd = c.data(i)
    except Exception:
        continue
    for k, p in pats.items():
        st = 0
        while True:
            j = dd.find(p, st)
            if j < 0:
                break
            found[k].append((i, j))
            st = j + 1
for k, v in found.items():
    print(f'{k}: {len(v)} hits')
    for i, j in v[:20]:
        print(f'    entry {i} @0x{j:x}')
