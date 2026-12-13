raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
from pathlib import Path
import struct, json
from PIL import Image, ImageDraw
p = Path(_ptp_config.value('input_dd0d90e954'))
for label in ('original', 'patch'):
    print('\n', label)
    for name in ('KERNING.BIN', 'KERNING_ENTRY.BIN', 'KERNING_NAME.BIN', 'KERNING_NAME_W.BIN'):
        d = (p / f'{label}_{name}').read_bytes()
        n = struct.unpack_from('<I', d)[0]
        rows = {}
        for i in range(n):
            r = d[4 + i * 28:4 + (i + 1) * 28]
            k = struct.unpack_from('<I', r)[0]
            raw = k.to_bytes(4, 'big').rstrip(b'\x00')
            try:
                c = raw.decode('utf-8')
            except:
                continue
            if c in '零崎紘可人心恋数乱日月火水木金土あいうえお漢字。、ー':
                rows[c] = struct.unpack_from('<IIHH4f', r)
        print(name, 'count', n, 'samples', [(c, rows.get(c)) for c in '零崎紘可汉數乱数'])
