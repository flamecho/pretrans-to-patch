raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
b = open(_ptp_config.value('input_e22560dd8a'), 'rb').read()
s = b.decode('utf-16-le', errors='ignore')
import re, collections
cnt = collections.Counter()
idx = []
for m in re.finditer('[\\u4e00-\\u9fff][\\u4e00-\\u9fff\\ue000-\\uf8ff]{6,}', s):
    idx.append((m.start(), m.end()))
print('kanji-run windows:', len(idx))
for st, en in idx[:8]:
    print(f'@{st}:', repr(s[st:min(en + 10, st + 70)]))
