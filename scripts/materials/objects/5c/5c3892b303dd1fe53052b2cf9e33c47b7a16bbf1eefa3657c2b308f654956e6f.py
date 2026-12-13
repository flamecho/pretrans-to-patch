raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, collections, re
d = open(_ptp_config.value('input_95d0f1d128'), 'rb').read()

def jp(s):
    n = sum((1 for c in s if 12288 <= ord(c) <= 12543 or 19968 <= ord(c) <= 40959 or 65281 <= ord(c) <= 65439 or (c in '…─―「」『』、。！？ー・')))
    return n / len(s) if s else 0
u = []
i = 656
while True:
    j = d.find(b'!\x03', i)
    if j < 0 or j + 10 > len(d):
        break
    i = j + 1
    A, B, C, n = struct.unpack('<4H', d[j + 2:j + 10])
    if not 1 <= n <= 2000 or j + 10 + 2 * n + 2 > len(d):
        continue
    try:
        s = d[j + 10:j + 10 + 2 * n].decode('utf-16le')
    except Exception:
        continue
    if jp(s) < 0.55:
        continue
    u.append((j, A, B, C, n, s))
mac = collections.Counter()
for x in u:
    for m in re.finditer('\\$([\\s\\S])', x[5]):
        mac[m.group(1)] += 1
print('macros', mac.most_common(12))
print('--- ruby samples ---')
for x in u:
    if '$[' in x[5]:
        print(hex(x[0]), x[5][:70])
print('--- newline/1e raw ---')
for x in u:
    if '\n' in x[5] or '\x1e' in x[5]:
        print(hex(x[0]), repr(x[5][:60]), d[x[0] - 4:x[0] + 12].hex(' '))
