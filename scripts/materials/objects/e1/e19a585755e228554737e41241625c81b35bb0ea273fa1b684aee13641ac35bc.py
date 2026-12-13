raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct

def parse(path, reclen=12, hdr=8):
    d = open(path, 'rb').read()
    return [struct.unpack('<6H', d[o:o + reclen]) for o in range(hdr, len(d) - reclen + 1, reclen)]
recs = parse('out1/FontData.l')
chars = [chr(r[0]) for r in recs]
sj = []
for ch in chars:
    try:
        sj.append(ch.encode('cp932'))
    except:
        sj.append(None)
codes = []
for b in sj:
    if b is None:
        codes.append(None)
        continue
    if len(b) == 1:
        codes.append(b[0])
    else:
        codes.append(b[0] << 8 | b[1])
seq = [c for c in codes if c is not None]
mono = all((seq[i + 1] > seq[i] for i in range(len(seq) - 1)))
print('FontData.l 按 SJIS 严格递增?', mono, ' 缺失(不能编cp932):', sum((1 for c in codes if c is None)))
print('前 20 个 SJIS 码:', ['%04X' % c for c in seq[:20]])
print('idx 130..300:')
for i in range(130, 300):
    print('  %3d %s  %s' % (i, chars[i], '%04X' % codes[i] if codes[i] else 'NA'))
