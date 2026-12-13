"""检验: 去掉所有 <0x81 的字节后, 剩余字节按 SJIS 解码是否成句?
也要处理 0x80-0x9F 里非 lead 的字节。
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
blob = open('out1/event.enc', 'rb').read()
n = struct.unpack('<I', blob[:4])[0]
ents = []
for k in range(n):
    A, B, C = struct.unpack('<3I', blob[16 + 12 * k:28 + 12 * k])
    sz = A & 2147483647
    if C and 40 <= sz <= len(blob):
        ents.append((k, C, sz))
d = blob[ents[1][1]:ents[1][1] + ents[1][2]]
keep = bytes((b for b in d if b >= 129))
print('方法A: 保留>=0x81 的字节, 长度', len(keep))
print(repr(keep.decode('cp932', 'replace')[:600]))
print()
print(repr(keep.decode('cp932', 'replace')[1500:2100]))
