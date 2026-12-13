raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, collections
sys.path.insert(0, _ptp_config.value('input_7eeca04eb5'))
from haruka_extract import decode_text
d = open(_ptp_config.value('input_65f5f1033b'), 'rb').read()
i = 0
n = 0
while True:
    i = d.find(b']\x17\x00]\x17\x00', i)
    if i < 0:
        break
    n += 1
    if n <= 4:
        lo = max(0, i - 50)
        hi = min(len(d), i + 90)
        print(f'5d17x2 @{i:#x}:', decode_text(d[lo:hi]))
    i += 1
print('5d17 x2 total:', n)
for pat, name in [(b'[\x16\x00[\x16\x00', '5b16x2'), (b']\x17\x00[\x16\x00[\x16\x00', '5d17+5b16x2')]:
    print(name, d.count(pat))
import haruka_extract as hx
vm = hx.load_varmap(_ptp_config.value('input_49d9be323b'))
missing = collections.Counter()
blob = d
i = 0
N = len(blob)
while i < N - 3:
    if blob[i] == 37:
        vid = blob[i + 1] | blob[i + 2] << 8
        if vid not in vm:
            missing[vid] += 1
        i += 3
    else:
        i += 1
print('unmapped ids (raw scan):', len(missing))
print('top unmapped:', [(hex(k), v) for k, v in missing.most_common(15)])
