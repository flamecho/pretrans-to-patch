"""打印重复出现的脚本片段完整上下文, 推断指令长度。"""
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

def show(start, end, label):
    print('=== %s @%d-%d ===' % (label, start, end))
    row = []
    for j in range(start, min(end, len(d))):
        row.append('%02x' % d[j])
    off = start
    line = []
    for i, b in enumerate(row):
        line.append(b)
        if len(line) == 16:
            print('  %-6d %s' % (off, ' '.join(line)))
            off += 16
            line = []
    if line:
        print('  %-6d %s' % (off, ' '.join(line)))
    print()
pat = bytes([124, 8, 236, 1, 124, 1, 124, 9, 236, 1])
pos = []
j = 0
while True:
    f = d.find(pat, j)
    if f < 0:
        break
    pos.append(f)
    j = f + 1
print('重复模式出现位置:', pos)
print()
if pos:
    show(pos[0] - 64, pos[0] + 48, '重复块上下文(entry1)')
show(300, 380, 'entry1 @300-380')
