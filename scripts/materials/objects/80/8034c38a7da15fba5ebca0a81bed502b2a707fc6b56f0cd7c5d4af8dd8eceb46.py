raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
d = open(_ptp_config.value('input_062a8bd024'), 'rb').read()
i = d.find('ちょうどよかった'.encode('cp932'))
lo = max(0, i - 200)
hi = i + 60
print('hex:', d[lo:hi].hex())
print()
print('dec:', d[lo:hi].decode('cp932', errors='replace'))
