raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, os, re
sys.path.insert(0, _ptp_config.value('input_475b48039c'))
import verite_extract as V
TA = V.TA_DIR
files = sorted(os.listdir(TA))
files = [f for f in files if not f.startswith('__')]
for f in files:
    data = open(os.path.join(TA, f), 'rb').read()
    try:
        evs = V.parse_tkg(data)
    except Exception as e:
        print('ERR', f, e)
        continue
    bad = 0
    for e in evs:
        if e[0] == 'msg':
            t = V.norm_text(e[2])
            if re.search('[\\x00-\\x08\\x0b\\x0c\\x0e-\\x1f]', t):
                bad += 1
    if bad:
        print('%-20s bad=%d' % (f, bad))
