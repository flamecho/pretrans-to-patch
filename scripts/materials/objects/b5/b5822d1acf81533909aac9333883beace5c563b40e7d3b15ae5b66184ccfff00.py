raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_c0340df705'))
from revision_common import *
import re, struct
raw = (WORK / 'original_QT_LIST.BIN').read_bytes()
n = struct.unpack_from('<I', raw)[0]
assert len(raw) == 4 + 324 * n
records = []
for i in range(n):
    row = raw[4 + 324 * i:4 + 324 * (i + 1)]
    strings = []
    for m in re.finditer(b'[\\x20-\\x7e\\x80-\\xff]{4,}', row):
        try:
            s = m.group().decode('cp932')
        except UnicodeDecodeError:
            continue
        if re.search('[ぁ-ヿ一-鿿]', s):
            strings.append({'start': m.start(), 'end': m.end(), 'text': s})
    records.append({'index': i, 'strings': strings, 'row_hex': row.hex()})
save(WORK / 'qt-records.json', records)
for r in records:
    print(r['index'], r['strings'])
print('FIELD ENDS', sorted(set(((s['start'], s['end']) for r in records for s in r['strings']))))
