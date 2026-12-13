raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re
d = open(_ptp_config.value('input_f0b8a174cc'), 'rb').read()
pat = re.compile(b'(?:[\\x81-\\x9f\\xe0-\\xfc][\\x40-\\xfc]|[\\x20-\\x7e])+')
OK = set(_ptp_config.value('text_data_8d76711d2d'))
out = []
seen = set()
for m in pat.finditer(d):
    try:
        t = m.group().decode('cp932')
    except Exception:
        continue
    t = t.strip()
    if len(t) < 2:
        continue
    ja = sum((1 for ch in t if ch in OK or '一' <= ch <= '鿿'))
    if ja / len(t) < 0.85:
        continue
    if not re.search('[ぁ-んァ-ヶー\\u4e00-\\u9fff]', t):
        continue
    if t not in seen:
        seen.add(t)
        out.append(t)
print('clean jp strings:', len(out))
open(_ptp_config.value('input_fc6a8bd086'), 'w', encoding='utf-8').write('\n'.join(out))
for s in out[:160]:
    print('  ', s[:110])
