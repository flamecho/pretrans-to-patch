raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import glob
files = sorted(glob.glob(_ptp_config.value('input_fb1d1b0e2c')))
best = None
bestc = 0
for fn in files:
    d = open(fn, 'rb').read()
    c = d.count(b'\x07\x18')
    if c > bestc:
        bestc = c
        best = fn
print('best file', best, 'count', bestc)
d = open(best, 'rb').read()
i = d.find(b'\x07\x18')
j = i + 3
buf = bytearray()
while j < len(d) and d[j] not in (0, 255):
    buf.append(d[j])
    j += 1
print('first text seg hex:', bytes(buf).hex())
print('cp932:', buf.decode('cp932', errors='replace'))
k = 0
segs = []
while True:
    i = d.find(b'\x07\x18', i + 1)
    if i < 0 or len(segs) >= 3:
        break
    j = i + 3
    b = bytearray()
    while j < len(d) and d[j] not in (0, 255):
        b.append(d[j])
        j += 1
    segs.append(bytes(b))
for idx, s in enumerate(segs):
    print(f'--- seg {idx} hex:', s.hex())
    print(f'--- seg {idx} cp932:', s.decode('cp932', errors='replace'))
