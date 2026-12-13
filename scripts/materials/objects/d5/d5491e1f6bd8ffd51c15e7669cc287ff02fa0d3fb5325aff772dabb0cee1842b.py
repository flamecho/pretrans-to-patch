raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_887fbeee19'))
import haruka_extract as hx
d = open(_ptp_config.value('input_0cc510ff30'), 'rb').read()
s = open(_ptp_config.value('input_329bf5508b'), encoding='utf-8-sig').read()
for t in ['弁慶さん', 'すみません']:
    print(t, [l[:40] for l in s.splitlines() if t in l][:4])
k = '弁慶さん'.encode('cp932')
i = 0
n = 0
while n < 6:
    i = d.find(k, i)
    if i < 0:
        break
    ctx = d[i:i + 40]
    pre = d[i - 3:i]
    print(f"@{i:#x} prev3={pre.hex()} ctx={ctx.decode('cp932', errors='replace')[:26]!r}")
    n += 1
    i += 1
