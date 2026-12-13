"""Read additional verified display data and compare the supplied base executable."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import hashlib
import json
from pathlib import Path
from night_ns_resources import ResourceReader
from prepare_shini import main_nso
from audit_shini_translation import flat_nso
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_60b796b2d5')
base, = [p for p in WORK.glob('*.nsp') if '[0100AFA01750C000]' in p.name]
reader = ResourceReader(base, WORK / 'repair_inputs')
try:
    main = main_nso(reader.nca)
    flat = flat_nso(main)
    (WORK / 'main_base').write_bytes(main)
    (WORK / 'main_base.flat').write_bytes(flat)
    update = (WORK / 'main.flat').read_bytes()
    summary = {'base_build_id': main[64:96].hex(), 'base_main_sha256': hashlib.sha256(main).hexdigest(), 'base_flat_bytes': len(flat), 'update_flat_bytes': len(update), 'base_flat_equal_update': flat == update}
    for name in reader.entries:
        if name.startswith('o_') and name.endswith('.csv'):
            data = reader.read(name)
            target = WORK / 'repair_inputs' / name
            target.write_bytes(data)
    (WORK / 'repair_inputs/base_executable.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False))
finally:
    reader.close()
from prepare_shini import archive
from audit_shini_translation import shini
entries, data = archive.load(WORK / 'resources/SCRDATA.BIN', WORK / 'resources/SCRDATA.ARC')
for entry in entries:
    if entry['name'] not in ('PRG_TEXT', 'PRG_PLATE'):
        continue
    ops, error = shini.D.disasm(archive.unpack_entry(data, entry))
    (WORK / ('repair_inputs/' + entry['name'] + '.json')).write_text(json.dumps(ops, ensure_ascii=False, indent=2), encoding='utf-8')
    print(entry['name'], [(hex(op), ident, args) for off, op, size, ident, args in ops[:42]])
