raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
b = open(_ptp_config.value('input_70c79085c6'), 'rb').read()
lines = b.decode('latin1').splitlines()
print('lines:', len(lines))
print('first 3:', lines[:3])
import collections
byext = collections.Counter()
for l in lines:
    if ',"' in l:
        h, n = l.split(',"', 1)
        n = n.rstrip('"')
        e = n.split('.')[-1].lower()
        byext[e] += 1
print(byext.most_common(20))
for l in lines:
    if ',"' in l:
        h, n = l.split(',"', 1)
        n = n.rstrip('"')
        e = n.split('.')[-1].lower()
        if e in ('msg', 'nbd', 'nhd', 'g1s', 'g1em', 'lst'):
            print(e, '|', h, '|', n)
