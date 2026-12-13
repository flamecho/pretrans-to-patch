"""扫描所有解包文件, 找可能的映射表:
 A) 512 字节 = 256×u16, 值集中在 Unicode 日文区
 B) 256 字节 = 256×u8 索引, 值单调或集中在某范围
 C) 表头含 256 计数
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import os, struct
roots = ['out1', 'out2']

def isjp(u):
    return 12352 <= u <= 12543 or 19968 <= u <= 40959 or 12288 <= u <= 12351 or (65280 <= u <= 65519)
for root in roots:
    for dp, dn, fn in os.walk(root):
        for f in fn:
            p = os.path.join(dp, f)
            try:
                d = open(p, 'rb').read()
            except:
                continue
            if len(d) < 512:
                continue
            step = 2
            for off in range(0, min(len(d) - 512, 200000), 2):
                vals = struct.unpack('<256H', d[off:off + 512])
                jp = sum((1 for v in vals if isjp(v)))
                if jp >= 200:
                    print('A) %s @%d: 日文 u16 %d/256  %s' % (p, off, jp, vals[:12]))
            for off in range(0, min(len(d) - 512, 200000), 2):
                vals = struct.unpack('>256H', d[off:off + 512])
                jp = sum((1 for v in vals if isjp(v)))
                if jp >= 200:
                    print('A> ) %s @%d: BE 日文 u16 %d/256 %s' % (p, off, jp, vals[:12]))
