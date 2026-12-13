"""解 ui/PSP/*.enc 的字符串, 用 SJIS 打印。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys
sys.path.insert(0, _ptp_config.value('input_af634d54c2'))
d = open('out1/ui/PSP/title.enc', 'rb').read()
n = struct.unpack('<I', d[:4])[0]
print('title.enc count=', n, ' size=', len(d))
ents = []
for k in range(n):
    A, B, C = struct.unpack('<3I', d[16 + 12 * k:28 + 12 * k])
    sz = A & 2147483647
    if C and 40 <= sz <= len(d):
        ents.append((k, C, sz))

def islead(c):
    return 129 <= c <= 159 or 224 <= c <= 252

def istrail(c):
    return 64 <= c <= 126 or 128 <= c <= 252
for k, C, sz in ents[:5]:
    seg = d[C:C + sz]
    print('--- entry %d size=%d ---' % (k, sz))
    print('  头 32:', ' '.join(('%02x' % b for b in seg[:32])))
    i = 0
    out = []
    while i < len(seg) - 1:
        if islead(seg[i]) and istrail(seg[i + 1]):
            j = i
            ch = []
            while j < len(seg) - 1 and islead(seg[j]) and istrail(seg[j + 1]):
                try:
                    ch.append(seg[j:j + 2].decode('cp932'))
                except:
                    break
                j += 2
            if len(ch) >= 3:
                out.append(''.join(ch))
            i = max(j, i + 1)
        else:
            i += 1
    for s in out[:20]:
        print('     ', s)
