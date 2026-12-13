raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os
root = _ptp_config.value('input_fa5e1c39a7')
targets = {'鎌倉': '鎌倉'.encode('cp932'), '京': '京'.encode('cp932')}
for dp, dn, fn in os.walk(root):
    for f in fn:
        p = os.path.join(dp, f)
        sz = os.path.getsize(p)
        try:
            d = open(p, 'rb').read()
        except:
            continue
        c = d.count(targets['鎌倉'])
        if c:
            pos = d.find(targets['鎌倉'])
            print(f'{p} ({sz}B): 鎌倉 x{c}, first@{pos:#x}')
            ctx = d[max(0, pos - 64):pos + 64]
            print('   ctx hex:', ctx.hex()[:160])
