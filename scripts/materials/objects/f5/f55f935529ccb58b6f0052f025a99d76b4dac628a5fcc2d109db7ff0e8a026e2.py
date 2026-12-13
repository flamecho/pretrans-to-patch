raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
d = open(_ptp_config.value('input_ac052c170d'), 'rb').read()
print(len(d))
for a, b in [(131280, 2100992), (2100992, 2101088), (2101072, 2101168)]:
    seg = d[a:b]
    print(hex(a), hex(b), len(seg))
    print(repr(seg[:200]))
