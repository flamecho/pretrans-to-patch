raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_08e399105a'))
import haruka_extract as hx
d = open(_ptp_config.value('input_80763e6ceb'), 'rb').read()
an = hx.load_addrnames(_ptp_config.value('input_489ec3d9b0'))
vm = hx.load_varmap(_ptp_config.value('input_fa651e00be'))
blob = d[450560:455168]
lines = hx.parse_messages(blob, vm, an)
for l in lines:
    if 'おい' in l or 'ずぶ' in l or '聞こえ' in l:
        print(repr(l))
