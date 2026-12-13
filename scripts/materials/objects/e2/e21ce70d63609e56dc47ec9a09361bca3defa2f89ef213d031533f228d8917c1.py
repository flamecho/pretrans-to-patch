raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, collections
d = open(_ptp_config.value('input_5eb226995f'), 'rb').read()
ids = collections.Counter()
i = 0
n = len(d)
while i < n - 3:
    if d[i] == 37:
        ids[struct.unpack_from('<H', d, i + 1)[0]] += 1
        i += 3
    else:
        i += 1
print('distinct ids (raw 0x25 scan):', len(ids))
print('top 30:', [(hex(k), v) for k, v in ids.most_common(30)])
print('max id', hex(max(ids)), 'total refs', sum(ids.values()))
