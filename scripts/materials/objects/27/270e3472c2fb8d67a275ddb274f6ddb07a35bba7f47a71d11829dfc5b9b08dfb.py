raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
b = open(_ptp_config.value('input_09e4bf4bfd'), 'rb').read()
assets = {}
for l in b.decode('latin1').splitlines():
    if ',"' in l:
        h, n = l.split(',"', 1)
        try:
            assets[int(h.rstrip('U'), 16)] = n.replace('\\\\', '\\')
        except:
            pass
vals = list(assets.values())[:5]
print([repr(v) for v in vals])
print('total', len(assets))
print('chap count:', sum((1 for v in assets.values() if 'CHAP' in v)))
