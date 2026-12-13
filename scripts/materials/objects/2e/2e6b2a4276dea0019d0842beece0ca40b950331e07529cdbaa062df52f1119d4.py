raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re
p = _ptp_config.value('input_5991345ba0')
d = open(p, 'rb').read()
print('size', len(d), 'magic', d[:4])
try:
    s = d.decode('utf-16-le', errors='ignore')
except Exception as e:
    s = ''
print('total decoded chars', len(s))
runs = re.findall('[\\u3000-\\u30ff\\u4e00-\\u9fff\\uFF00-\\uFFEFA-Za-z0-9ぁ-んァ-ヶ！？、。：・（）「」\\s]{3,}', s)
print('num runs', len(runs))
seen = 0
for r in runs:
    if seen >= 40:
        break
    r2 = r.strip()
    if len(r2) >= 3:
        print(repr(r2))
        seen += 1
