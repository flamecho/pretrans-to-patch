raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_d174d90096'))
import haruka_extract as hx
d = open(_ptp_config.value('input_d5c7e194ed'), 'rb').read()
an = hx.load_addrnames(_ptp_config.value('input_a35aee9560'))
vm = hx.load_varmap(_ptp_config.value('input_d46bf78696'))
blob = d[450560:455168]
lines = hx.parse_messages(blob, vm, an)
for k, l in enumerate(lines):
    print(k, repr(l[:70]))
