raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
s = open(_ptp_config.value('input_b319178be7'), encoding='utf-8').read()
s = s.replace('old_＄holder', 'old_dollar_holder')
open(_ptp_config.value('input_b319178be7'), 'w', encoding='utf-8').write(s)
print('patched')
