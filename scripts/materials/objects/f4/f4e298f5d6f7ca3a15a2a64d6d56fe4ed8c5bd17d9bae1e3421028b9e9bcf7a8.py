raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
b = open(_ptp_config.value('input_8dc91f70e8'), 'rb').read()
lines = b.decode('latin1').splitlines()
import collections
byext = collections.defaultdict(list)
for l in lines:
    if ',"' in l:
        h, n = l.split(',"', 1)
        n = n.replace('\\\\', '\\')
        byext[n.split('.')[-1].lower()].append((h.rstrip('U'), n))
for e in ('msg', 'nbd', 'nhd', 'g1s', 'g1em', 'lst', 'dat', 'bin'):
    print(f'=== .{e}: {len(byext[e])}')
    for h, n in byext[e][:15]:
        print('   ', h, n)
