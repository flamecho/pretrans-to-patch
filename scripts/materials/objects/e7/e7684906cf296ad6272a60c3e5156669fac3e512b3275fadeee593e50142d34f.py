raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
s = open(_ptp_config.value('input_592de8331a'), encoding='utf-8-sig').read()
lines = s.splitlines()
n = 0
for i, ln in enumerate(lines):
    if '〓' in ln:
        n += 1
        print(f'{n:2d}. {ln[:70]}')
