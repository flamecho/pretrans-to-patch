"""找「同一句子的明文版」与「含gap版」配对:
思路: 明文短语(如 ありません / ください / ございます)出现处,
若其位置在 gap 版里对应的字节数不足, 说明有压缩."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, collections
blob = open('out1/event.enc', 'rb').read()
for ch, name in [('り', 'り'), ('か', 'か'), ('が', 'が'), ('い', 'い'), ('ん', 'ん'), ('ま', 'ま'), ('す', 'す')]:
    sj = blob.count(ch.encode('cp932'))
    print('%s(%s) 明文出现 %d, SJIS=%s' % (name, ch, sj, ch.encode('cp932').hex()))
print()
c = collections.Counter()
for i in range(len(blob) - 1):
    if blob[i] == 170:
        c[blob[i + 1]] += 1
print('0xAA total', sum(c.values()), 'top next:', [(hex(b), v) for b, v in c.most_common(10)])
