raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re
base = _ptp_config.value('input_603a7d1093')
files = ['mainmenu.dxr', 'memorial/main.dxr', 'minigame.dxr', 'janken.dxr', 'quiz.dxr', 'visual.dxr', 'dta.dxr', 'block.dxr', 'momate/DATA/main.dxr', 'momate_a/DATA/main.dxr', 'momate_menu.dxr']
keys = _ptp_config.value('keys_2a4bbed5af')
for f in files:
    d = open(base + f, 'rb').read()
    hits = []
    for k in keys:
        b = k.encode('cp932')
        i = d.find(b)
        if i >= 0:
            hits.append(k + '@' + hex(i))
    print(f, len(d), hits)
