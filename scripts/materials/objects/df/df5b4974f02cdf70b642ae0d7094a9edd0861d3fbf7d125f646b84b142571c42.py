raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
from capstone import *
import struct, json, datetime
root = Path(_ptp_config.value('input_a9c50db28d'))
elf = Path(_ptp_config.value('input_229ff36cf3')).read_bytes()
f = elf[192:]
raw = next(Path(_ptp_config.value('input_3d0d9e0ad7')).glob('00001_*')).read_bytes()
survey = json.loads((root / 'raw-resource-survey.json').read_text(encoding='utf-8'))
targets = {x['offset'] + 11051008: {'raw_offset': hex(x['offset']), 'tx': x} for x in survey['textures']}
results = []
for val, meta in targets.items():
    data = []
    for a in range(505772, 800496 - 3):
        if f[a:a + 4] == struct.pack('<I', val):
            data.append(hex(a))
    results.append({'pool_offset': hex(val), 'raw_offset': meta['raw_offset'], 'data_exact_refs': data, 'code_pairs': []})
by = {int(r['pool_offset'], 16): r for r in results}
words = struct.unpack_from('<%dI' % (505772 // 4), f)
for i, w in enumerate(words):
    if w >> 26 not in (9, 13):
        continue
    reg = w >> 21 & 31
    for j in range(i - 1, max(-1, i - 17), -1):
        u = words[j]
        if u >> 26 == 15 and u >> 16 & 31 == reg:
            low = w & 65535
            if w >> 26 == 9 and low >= 32768:
                low -= 65536
            val = ((u & 65535) << 16) + low
            if val in by:
                by[val]['code_pairs'].append({'high': hex(j * 4), 'low': hex(i * 4), 'high_word': hex(u), 'low_word': hex(w)})
            break
phoff = struct.unpack_from('<I', elf, 28)[0]
phsize, phnum = struct.unpack_from('<HH', elf, 42)
ph = [struct.unpack_from('<8I', elf, phoff + i * phsize) for i in range(phnum)]
r = next((h for h in ph if h[0] == 1879048352))
rel = [struct.unpack_from('<II', elf, r[1] + i) for i in range(0, r[4], 8)]
for item in results:
    for pair in item['code_pairs']:
        pair['relocations'] = [(hex(a), hex(b)) for a, b in rel if a in (int(pair['high'], 16), int(pair['low'], 16))]
print(json.dumps(results, ensure_ascii=False, indent=2))
(root / 'agent_native' / 'raw-resource-xrefs.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
print('fontmap ref relocs', [(hex(a), hex(b)) for a, b in rel if a in (776, 780, 828, 848)])
