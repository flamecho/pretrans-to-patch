raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
from collections import Counter
import json
import re
import struct
from build_vinculum_zh import translations, NAMES
w = Path(__file__).resolve().parents[1] / _ptp_config.value('input_57714de12c')
p = w / 'unpacked/romfs/Data/Managed/Metadata/global-metadata.dat'
raw = p.read_bytes()
header = struct.unpack_from('<8I', raw)
print('HEADER', header)
assert header[0] == 4205910959
table, size, pool, nbytes = header[2:6]
assert size % 8 == 0 and table + size <= len(raw) and (pool + nbytes <= len(raw))
rows = []
for i, (n, off) in enumerate(struct.iter_unpack('<II', raw[table:table + size])):
    assert off + n <= nbytes
    try:
        s = raw[pool + off:pool + off + n].decode('utf-8')
    except UnicodeError:
        continue
    if re.search('[\u3040-ヿ一-鿿]', s):
        rows.append({'index': i, 'offset': off, 'length': n, 'source': s})
(w / 'repair_metadata_literals.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
print('JP literals', len(rows))
for r in rows:
    print('LIT', r['index'], repr(r['source']))
db, = Path(_ptp_config.value('input_d46457b7ac')).glob('*Vinculum*.zip')
exact, _, _ = translations(db)
for i, name in NAMES.items():
    if not name:
        continue
    variants = Counter()
    for s, values in exact.items():
        if not s.startswith(name + '「') and (not s.startswith(name + '（')):
            continue
        for tr in values:
            m = re.match('^([^「（\\r\\n]+)[「（]', tr)
            if m:
                variants[m[1]] += 1
    print('NAME', i, name, variants)
