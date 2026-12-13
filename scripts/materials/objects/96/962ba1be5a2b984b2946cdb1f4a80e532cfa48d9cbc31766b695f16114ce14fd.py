"""Read the original native code and metadata for static repair checks."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import hashlib
import json
from pathlib import Path
from night_ns_resources import ResourceReader
from prepare_shini import main_nso
from audit_shini_translation import flat_nso
work = Path(__file__).resolve().parents[1] / _ptp_config.value('input_32c9b566b7')
source = Path(_ptp_config.value('input_745f8e009b'))
reader = ResourceReader(source, work)
try:
    metadata = reader.read('Data/Managed/Metadata/global-metadata.dat')
    main = main_nso(reader.nca)
    flat = flat_nso(main)
    (work / 'global-metadata.dat').write_bytes(metadata)
    (work / 'main').write_bytes(main)
    (work / 'main.flat').write_bytes(flat)
    result = {'source': str(source), 'main_sha256': hashlib.sha256(main).hexdigest(), 'metadata_sha256': hashlib.sha256(metadata).hexdigest(), 'main_bytes': len(main), 'flat_bytes': len(flat), 'build_id': main[64:96].hex().upper()}
    (work / 'repair_native_source.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False))
finally:
    reader.close()
