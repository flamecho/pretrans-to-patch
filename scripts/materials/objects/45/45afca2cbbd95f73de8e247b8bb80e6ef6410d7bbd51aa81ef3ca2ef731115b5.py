raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
from collections import Counter, defaultdict
import json
import re
from audit_yamiiro import pak, instructions, yami, u16
w = Path(__file__).resolve().parents[1] / _ptp_config.value('input_e0f29e5fa1')
r = w / 'resources'
text = json.loads((w / 'text_positions.json').read_text('utf-8'))
names = Counter()
for row in text['segments']:
    source = row['text']
    body = yami.strip_name(source)
    prefix = source[:-len(body)] if body else source
    if prefix:
        names[prefix] += 1
print('NAMEPLATES', names)
inventory = []
for p in (r / 'SCRIPT.PAK', r / 'PARAM.PAK'):
    raw = p.read_bytes()
    d = pak(raw)
    print('ARCHIVE', p.name, 'members', len(d['names']))
    for name, (off, size) in zip(d['names'], d['entries']):
        if p.name == 'SCRIPT.PAK' and (not name.startswith('_')):
            continue
        b = raw[off:off + size]
        print('MEMBER', name, size, b[:80].hex(), repr(b[:80]))
        if size > 300000:
            continue
        for m in re.finditer(b'[^\\0]{3,1000}(?=\\0)', b):
            try:
                s = m[0].decode('utf-8')
            except UnicodeError:
                continue
            if not re.search('[\u3040-ヿ一-鿿]', s):
                continue
            inventory.append({'archive': p.name, 'member': name, 'offset': m.start(), 'encoding': 'utf-8', 'source': s})
            print('U8', m.start(), repr(s))
(w / 'repair_metadata_strings.json').write_text(json.dumps(inventory, ensure_ascii=False, indent=2), encoding='utf-8')
