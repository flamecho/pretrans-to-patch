raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
b = open(_ptp_config.value('input_7b5af9a24a'), 'rb').read()
s = b.decode('utf-16-le', errors='ignore')
print('chars:', len(s))
import re
for m in re.finditer('[\\ue000-\\uf8ff]{3,}', s):
    i = m.start()
    print(f'@{i}:', repr(s[max(0, i - 40):i + 60]))
    break
import collections
c = collections.Counter((ch for ch in s if '\ue000' <= ch <= '\uf8ff'))
print('distinct PUA:', len(c))
print('top20:', [(hex(ord(k)), v) for k, v in c.most_common(20)])
print('PUA min/max:', hex(min((ord(k) for k in c))), hex(max((ord(k) for k in c))))
