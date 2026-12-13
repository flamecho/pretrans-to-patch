raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_ac6b273a6e'))
from revision_common import *
import struct, re
flat = (WORK / 'main.flat').read_bytes()
for s in json.loads((REPORT / 'native-literal-candidates.json').read_text('utf8'))['strings']:
    if any((k in s['text'] for k in ('ITEM_LIST', 'QT_LIST', 'STORYFLOW', '名前', '姓', '名を'))):
        print('LITERAL', s)
for name in ('ITEM_LIST.BIN', 'QT_LIST.BIN'):
    raw = (WORK / f'original_{name}').read_bytes()
    print(name, len(raw), 'COUNT', struct.unpack_from('<I', raw)[0])
    for i in range(0, min(len(raw), 192), 16):
        print(hex(i), raw[i:i + 16].hex(), repr(raw[i:i + 16]))
items = (WORK / 'original_ITEM_LIST.BIN').read_bytes()
pos = 4
records = []
try:
    for i in range(struct.unpack_from('<I', items)[0]):
        start = pos
        header = items[pos:pos + 12]
        pos += 12
        strings = []
        for j in range(2):
            length, pad = struct.unpack_from('<II', items, pos)
            pos += 8
            assert pad == -length % 4, (i, j, pos, length, pad)
            text = items[pos:pos + length].decode('utf8')
            pos += length
            assert items[pos:pos + pad] == b'\x00' * pad
            pos += pad
            strings.append(text)
        records.append({'index': i, 'start': start, 'header_hex': header.hex(), 'strings': strings})
    assert pos == len(items), (pos, len(items))
    save(WORK / 'item-records.json', records)
    print('ITEM PARSED', len(records), 'examples', records[:3])
except Exception as error:
    print('ITEM FAILED', repr(error), 'pos', pos)
