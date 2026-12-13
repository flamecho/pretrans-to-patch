raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_99339a0b05 as _ptp_config
from pathlib import Path
import hashlib
import json
import sys
import struct
from collections import Counter
ROOT = Path(__file__).parent
sys.path[:0] = [_ptp_config.value('input_186d02ccbd'), _ptp_config.value('input_0f39af5067'), _ptp_config.value('input_087cb69cea')]
from bws_ffu_font import read_uf, write_uf
from _lib.cri_cpk_reader import CPK
intake = json.loads((ROOT / 'intake.json').read_text(encoding='utf-8'))
cpk = CPK(str(ROOT / 'inputs/current_SYSTEM.cpk'))
font_entries = [e for e in cpk.entries if e['name'].lower().endswith(('.ffu', '.uf', '.ttf', '.otf'))]
report = dict(cpk_member_count=len(cpk.entries), fonts=[])
for entry in font_entries:
    data = cpk.raw(entry)
    name = Path(entry['name']).name
    destination = ROOT / 'inputs/current_fonts' / name
    destination.parent.mkdir(exist_ok=True)
    destination.write_bytes(data)
    font = read_uf(data)
    assert write_uf(font) == data
    original_bytes = (ROOT / 'inputs' / name).read_bytes()
    original = read_uf(original_bytes)
    metrics = lambda b: dict(nominal_u16=struct.unpack_from('<4H', b, 8), palette=b[40:104].hex())
    record = dict(member=entry['name'], bytes=len(data), sha256=hashlib.sha256(data).hexdigest(), original_glyphs=len(original.glyphs), current_glyphs=len(font.glyphs), original_width_height=Counter(((w, h) for w, h, _ in original.glyphs)).most_common(10), current_width_height=Counter(((w, h) for w, h, _ in font.glyphs)).most_common(10), original_metrics=metrics(original_bytes), current_metrics=metrics(data), same_prefix=original.prefix == font.prefix, same_footer=original.footer == font.footer, original_mappings_preserved=all((font.mapping.get(k) == v for k, v in original.mapping.items())))
    report['fonts'].append(record)
    print(json.dumps(record, ensure_ascii=False), flush=True)
cpk.f.close()
(ROOT / 'current_font_inventory.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
h = hashlib.sha256()
with Path(intake['source_game_pkg']).open('rb') as source:
    while (chunk := source.read(8 * 1024 * 1024)):
        h.update(chunk)
pkg_hash = h.hexdigest()
assert pkg_hash == intake['expected_source_pkg_sha256'], pkg_hash
intake['verified_source_pkg_sha256'] = pkg_hash
(ROOT / 'intake.json').write_text(json.dumps(intake, ensure_ascii=False, indent=2), encoding='utf-8')
print('source_pkg_sha256 verified:', pkg_hash, flush=True)
