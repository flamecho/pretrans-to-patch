"""dump 某个 NCA 头的指定区间（十六进制）。用法: probe2.py <xci> <nca名子串> <off> <len>"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import switch_nca as S
import xci_romfs as B
path, sub_name = (sys.argv[1], sys.argv[2])
o = int(sys.argv[3], 0)
n = int(sys.argv[4], 0)
keys = S.load_keys(B.KEYSET)
_p, ents = B.open_xci(path)
for name, (off, size) in ents.items():
    if sub_name not in name:
        continue
    sub = B.Sub(path, off, size)
    hdr = S.xts_decrypt(bytes.fromhex(keys['header_key'][:32]), bytes.fromhex(keys['header_key'][32:64]), 0, sub.read(8192))
    print('== %s' % name)
    d = hdr[o:o + n]
    for i in range(0, len(d), 16):
        a = d[i:i + 16]
        print('%08x  %-48s %s' % (o + i, a.hex(' '), ''.join((chr(c) if 32 <= c < 127 else '.' for c in a))))
