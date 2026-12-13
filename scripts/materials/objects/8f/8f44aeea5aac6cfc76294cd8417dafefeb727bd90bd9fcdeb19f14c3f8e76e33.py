raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json
runs = json.load(open(_ptp_config.value('input_5d17cd84a8')))

def is_lead(x):
    return 129 <= x <= 159 or 224 <= x <= 239
d = open(_ptp_config.value('input_9c9f663762'), 'rb').read()
res = []
i = 0
while i < len(d) - 1:
    if is_lead(d[i]):
        j = i
        buf = bytearray()
        while j + 1 < len(d):
            if is_lead(d[j]):
                buf += d[j:j + 2]
                j += 2
            elif d[j] == 10 and j + 1 < len(d) and is_lead(d[j + 1]):
                buf.append(10)
                j += 1
            else:
                break
        if len(buf) >= 20:
            res.append(bytes(buf))
        i = j
    else:
        i += 1
print('=== cp932 direct decode ===')
ok = 0
for r in res[:15]:
    try:
        s = r.decode('cp932')
        print(' ', s)
        ok += 1
    except Exception as e:
        s = r.decode('cp932', errors='replace')
        print(' ~', s)
print(ok, '/', len(res))
