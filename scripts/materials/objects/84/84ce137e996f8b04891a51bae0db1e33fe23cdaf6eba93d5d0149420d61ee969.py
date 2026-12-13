raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import glob, collections
files = sorted(glob.glob(_ptp_config.value('input_cf4e39b597')))
cnts = []
for fn in files:
    d = open(fn, 'rb').read()
    cnts.append((d.count(b'\x07\x18'), len(d), fn))
cnts.sort(reverse=True)
print('top 10 by 07 18 count:')
for c, l, f in cnts[:10]:
    print(f'  {c:5d}  {l:7d}B  {f}')
print('files with 0 count:', sum((1 for c, _, _ in cnts if c == 0)), '/', len(cnts))
big = cnts[0][2]
d = open(big, 'rb').read()
print('=== biggest file', big, len(d))
print('head 96B:', d[:96].hex())
hist = collections.Counter(d)
print('top 20 bytes:', [(hex(b), n) for b, n in hist.most_common(20)])
