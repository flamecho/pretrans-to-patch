"""精确看 '「昨日からぞろ' 后面的字节, 找出句中被截断的码。"""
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

def dump(lo, hi, label):
    print('=== %s (%d-%d) ===' % (label, lo, hi))
    for base in range(lo, hi, 16):
        row = d[base:base + 16]
        print('  %-6d %-47s | %s' % (base, ' '.join(('%02x' % b for b in row)), row.decode('cp932', 'replace').replace('\n', '\\n')))
    print()
dump(1216, 1250, '「この騒ぎは一体何だい！」')
dump(1263, 1300, '「昨日からぞろ...')
dump(1287, 1330, '武器持った連中...')
dump(1380, 1420, '見廻組...')
