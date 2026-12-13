raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
b = open(_ptp_config.value('input_041a725473'), 'rb').read()
lines = b.decode('latin1').splitlines()
for l in lines:
    if ',"' in l:
        h, n = l.split(',"', 1)
        n = n.rstrip('"')
        e = n.split('.')[-1].lower()
        if e in ('bin', 'dat', 'lst', 'nhd', 'g1s', 'g1em', 'nbd', 'msg'):
            print(e.ljust(4), '|', h, '|', n)
