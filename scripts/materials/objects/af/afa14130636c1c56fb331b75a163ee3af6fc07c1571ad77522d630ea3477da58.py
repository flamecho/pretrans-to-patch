raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re
p = _ptp_config.value('input_914b135910')
s = open(p, encoding='utf-8').read()
lines = s.splitlines()
for i, l in enumerate(lines):
    if l.startswith('| 2 | マスケティア Musketeer -Le Sang des Chevaliers- |'):
        lines[i] = _ptp_config.value('text_data_47cd7a688c')
        break
lines[7] = '> ~~未完成（2 款）~~ 2026-09-29 更新：マスケティア 已破解完成；仅剩遥か Ultimate（PUA 编码，数据层不可逆）。'
s = '\n'.join(lines)
open(p, 'w', encoding='utf-8').write(s)
print('patched')
