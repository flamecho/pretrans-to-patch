"""Read only the native executables needed for font/layout consumer analysis."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import hashlib
import json
import sys
from night_ns_resources import ResourceReader
from prepare_shini import main_nso
from audit_shini_translation import flat_nso
ROOT = Path(__file__).resolve().parents[1]
sources = Path(_ptp_config.value('input_1f13806227'))
for key, pattern in [('bws', '*BLACK WOLVES*'), ('ghp', '*Glass Heart*'), ('yamiiro', '*闇色の魔珠*')]:
    work = ROOT / (_ptp_config.value('input_d424bf4073') + key)
    if (work / 'main.flat').exists():
        continue
    candidates = [p for p in sources.glob(pattern) if p.suffix.lower() in ('.xci', '.nsp')]
    if not candidates:
        candidates = [p for p in work.glob('*.xci')]
    source, = candidates
    r = ResourceReader(source, work)
    try:
        nso = main_nso(r.nca)
        flat = flat_nso(nso)
        (work / 'main').write_bytes(nso)
        (work / 'main.flat').write_bytes(flat)
        print(key, 'main', len(nso), len(flat), hashlib.sha256(nso).hexdigest(), flush=True)
    finally:
        r.close()
