raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_da32418ec6'))
import haruka_extract as hx
vm = hx.load_varmap(_ptp_config.value('input_94b3806694'))
print('varmap entries:', len(vm))
lines = hx.from_event_sce(_ptp_config.value('input_eef70089f9'), _ptp_config.value('input_d30bf91b56'), vm)
print('lines:', len(lines))
ph = sum((1 for l in lines if '〓' in l))
print('lines still containing 〓:', ph)
hits = [l for l in lines if '十二月十日' in l]
for h in hits:
    print('TEST:', h)
old = [l for l in lines if '十二月十日――〓' in l]
print('old unresolved pattern count:', len(old))
