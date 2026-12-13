raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_e1862020df'))
from revision_common import *
from digit_ui_zh import UI_TRANSLATIONS
import gzip, struct, re
from collections import Counter
source = json.loads(gzip.decompress((WORK / 'source_messages.json.gz').read_bytes()))
base = json.loads(gzip.decompress((WORK / 'baseline_messages.json.gz').read_bytes()))
literal = json.loads((REPORT / 'native-literal-candidates.json').read_text('utf-8'))
missing = [s for s in literal['strings'] if s['text'] not in UI_TRANSLATIONS and re.search('[ぁ-ヿ一-鿿]', s['text'])]
print('UNLISTED_NATIVE', json.dumps(missing, ensure_ascii=False, indent=2))
for m in ('KERNING.BIN', 'KERNING_ENTRY.BIN'):
    raw = (WORK / f'original_{m}').read_bytes()
    count = struct.unpack_from('<I', raw)[0]
    rows = [struct.unpack_from('<IIHH4f', raw, 4 + i * 28) for i in range(count)]
    widths = {r[0]: r[2] for r in rows}

    def width(t):
        return sum((widths.get(int.from_bytes(c.encode('utf-8').ljust(3, b'\x00'), 'big'), 36) - 8 for c in t.replace('#', '').replace('&', '紘可'))) + 8
    lines = [(width(line), r['ordinal'], line) for r in source if r['opcode'] == 16 for line in r['text'].split('\\')]
    print(m, 'metrics', Counter(((r[2], r[3]) for r in rows)).most_common(10), 'widest_source', sorted(lines, reverse=True)[:6])
print('MODES', Counter(((r['speaker'],) for r in source if r['opcode'] == 16)).most_common(5))
progress(_ptp_config.value('text_data_7815bdc58f'))
