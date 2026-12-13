"""1) 在 TextData.bin 里找 '物語が進行' 等, 确认 event.enc 里那些 SJIS 串的来源;
   2) 解析 FullFontData.l / IndDivFontData.l, 看 index->unicode 是否按 SJIS 顺序。
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
d1 = open('out1/text/TextData.bin', 'rb').read()
d2 = open('out1/text/TextDataEx.bin', 'rb').read()
for name, pat in [('物語が進行', '物語が進行'.encode('cp932')), ('重要依頼', '重要依頼'.encode('cp932')), ('黒鉄屋', '黒鉄屋'.encode('cp932'))]:
    print('%-12s TextData.bin:%d  TextDataEx.bin:%d' % (name, d1.find(pat), d2.find(pat)))
print()

def parse(path, reclen=12, hdr=8):
    d = open(path, 'rb').read()
    h = struct.unpack('<4H', d[0:8])
    recs = []
    off = hdr
    while off + reclen <= len(d):
        recs.append(struct.unpack('<6H', d[off:off + reclen]))
        off += reclen
    return (h, recs)
for p in ['out1/FullFontData.l', 'out1/IndDivFontData.l']:
    h, recs = parse(p)
    print('=== %s hdr=%s n=%d ===' % (p, h, len(recs)))
    print('  前 24:', ''.join((chr(r[0]) for r in recs[:24])))
    print('  末 12:', ''.join((chr(r[0]) for r in recs[-12:])))
    for target, lbl in [(20124, '亜'), (12354, 'あ'), (12450, 'ア'), (12289, '、'), (12288, '\u3000')]:
        idx = [i for i, r in enumerate(recs) if r[0] == target]
        print('  %s U+%04X -> index %s' % (lbl, target, idx[:5]))
    print()
