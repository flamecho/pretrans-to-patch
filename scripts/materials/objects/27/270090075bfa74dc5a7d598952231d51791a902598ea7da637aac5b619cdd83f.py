"""探查 XCI 内各 NCA 的 section 头（判 romfs 段位置）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import switch_nca as S
import xci_romfs as B
path = sys.argv[1]
keys = S.load_keys(B.KEYSET)
_p, ents = B.open_xci(path)
for name, (off, size) in sorted(ents.items(), key=lambda x: -x[1][1]):
    if not name.endswith('.nca'):
        continue
    sub = B.Sub(path, off, size)
    hdr = S.xts_decrypt(bytes.fromhex(keys['header_key'][:32]), bytes.fromhex(keys['header_key'][32:64]), 0, sub.read(5632))
    print('== %s size=0x%x magic=%s keygen=%d kaek=%d' % (name, size, hdr[512:516], hdr[518], hdr[519]))
    for i in range(4):
        e = hdr[576 + i * 16:592 + i * 16]
        ms = int.from_bytes(e[0:4], 'little') * 512
        me = int.from_bytes(e[4:8], 'little') * 512
        h = hdr[1024 + i * 512:1024 + i * 512 + 96]
        print('   sec%d off=0x%-10x end=0x%-10x hdr0=%s hdr20=%s' % (i, ms, me, h[:4].hex(), h[32:40].hex()))
