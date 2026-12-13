"""参照明文档 (簇1952 = 0x3d0000) 与 压缩档 0x3d5000(E) 的对照 dump"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys
CAR = 'PSP_GAME/USRDIR/FUSHIDATA/UNION/THEDAT.CAR'
d = open(CAR, 'rb').read()
print('CAR size', hex(len(d)))

def hx(b, base=0):
    for i in range(0, len(b), 16):
        row = b[i:i + 16]
        print('%08x  %-47s  %s' % (base + i, ' '.join(('%02x' % c for c in row)), ''.join((chr(c) if 32 <= c < 127 else '.' for c in row))))
print('\n=== 明文档 0x3d0000 前 0x200 ===')
hx(d[3997696:3998208], 3997696)
print('\n=== 压缩档 E 0x3d5000 前 0x60 (前缀尾) ===')
hx(d[4018176 + 416:4018176 + 576], 4018592)
print('\n=== E 的 256 项词表 ===')
pre = d[4018176:4018176 + 512]
for i in range(0, 256, 16):
    print('%02x:' % i, ' '.join(('%02x%02x' % (pre[2 * j], pre[2 * j + 1]) for j in range(i, i + 16))))
