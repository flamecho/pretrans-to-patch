"""看 fragmentation 处的原始字节, 找单字节假名码。"""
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
dump(2100 - 32, 2130, '疑似断裂 2100')
dump(2268 - 32, 2300, '疑似断裂 2268')
dump(1700 - 32, 1740, '疑似断裂 1700')
