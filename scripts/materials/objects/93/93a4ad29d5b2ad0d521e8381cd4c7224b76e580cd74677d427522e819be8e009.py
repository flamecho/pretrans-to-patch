raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re
d = open(_ptp_config.value('input_2809eb2102'), 'rb').read()
segs = d.split(b'\x00')
OK = set(_ptp_config.value('text_data_b2bbafd334'))

def jp_ok(t):
    if not t:
        return False
    ja = sum((1 for ch in t if ch in OK or '一' <= ch <= '鿿' or '゠' <= ch <= 'ヿ'))
    return ja / len(t) >= 0.9 and re.search('[ぁ-んァ-ヶー\\u4e00-\\u9fff]', t)
runs = []
cur = []
for s in segs:
    try:
        t = s.decode('cp932')
    except Exception:
        t = None
    if t is None or len(t) == 0:
        if len(cur) >= 3:
            runs.append(cur)
        cur = []
        continue
    if len(t) <= 200 and jp_ok(t):
        cur.append(t)
    else:
        if len(cur) >= 3:
            runs.append(cur)
        cur = []
if len(cur) >= 3:
    runs.append(cur)
print('runs:', len(runs), 'total strings:', sum((len(r) for r in runs)))
allstr = []
for r in runs:
    allstr.extend(r)
open(_ptp_config.value('input_fe20f8a194'), 'w', encoding='utf-8').write('\n'.join(allstr))
for i, r in enumerate(runs):
    if any((re.search('[ぁ-んァ-ヶ]', x) for x in r)):
        if len(r) >= 3:
            print('--- run %d (%d) ---' % (i, len(r)))
            for x in r[:14]:
                print('    ', x[:100])
