raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
import gzip, json
from pathlib import Path
w = Path(_ptp_config.value('input_d5bcc3308c'))
a = json.loads(gzip.decompress((w / 'source_messages.json.gz').read_bytes()))
b = json.loads(gzip.decompress((w / 'baseline_messages.json.gz').read_bytes()))
sc = sum((x['text'].count('#') for x in a if x['opcode'] == 16))
bc = sum((x['text'].count('#') for x in b if x['opcode'] == 16))
print('source emphasis delimiters', sc, 'baseline emphasis delimiters', bc)
print('specials', [(x['file'], x['ordinal'], x['text'], y['text']) for x, y in zip(a, b) if x['opcode'] == 16 and '#' in x['text']][:5])
for m in ('KERNING.BIN', 'KERNING_ENTRY.BIN', 'KERNING_NAME.BIN', 'KERNING_NAME_W.BIN'):
    import struct
    d = (w / f'original_{m}').read_bytes()
    count = struct.unpack_from('<I', d)[0]
    print(m, 'map_count', count)
