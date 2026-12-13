raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_29f62f5fc1'))
from revision_common import *
import struct, re, gzip, zipfile
from digit_ui_zh import UI_TRANSLATIONS
from collections import Counter
li = json.loads((REPORT / 'native-literal-candidates.json').read_text('utf-8'))
for s in li['strings']:
    if s['text'] not in UI_TRANSLATIONS and re.search('[ぁ-ヿ一-鿿]', s['text']) and (len(s['text']) < 130):
        print(s['hex'], str(s['refs']), repr(s['text']))
for m in ('KERNING.BIN', 'KERNING_ENTRY.BIN'):
    raw = (WORK / f'original_{m}').read_bytes()
    n = struct.unpack_from('<I', raw)[0]
    rows = [struct.unpack_from('<IIHH4f', raw, 4 + i * 28) for i in range(n)]
    for c in 'Aaz019。，！？…—（）「」\u3000 ':
        k = int.from_bytes(c.encode('utf8').ljust(3, b'\x00'), 'big')
        found = [r for r in rows if r[0] == k]
        print(m, repr(c), [(r[:4], tuple((round(v * 8192) for v in r[4:]))) for r in found])
data = (WORK / 'main.flat').read_bytes()
for a in (707792, 707796, 707804, 1551063):
    print(hex(a), data[a:a + 24].hex(), struct.unpack_from('<I', data, a)[0])
