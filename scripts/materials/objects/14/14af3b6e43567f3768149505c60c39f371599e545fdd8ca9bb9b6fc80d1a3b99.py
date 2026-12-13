raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json
msgs = json.load(open(_ptp_config.value('input_e763eba348')))

def dec(m):
    out = []
    for h in m:
        if h == '0a':
            out.append('⏎')
            continue
        b = bytes.fromhex(h)
        try:
            out.append(b.decode('cp932'))
        except:
            out.append('?')
    return ''.join(out)
for m in msgs[:15]:
    print(dec(m))
