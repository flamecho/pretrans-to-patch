raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_a7e7690570 as _ptp_config
import json, sys
from pathlib import Path
work = Path(_ptp_config.value('input_b1045deecb'))
sys.path.insert(0, str(work / 'patcher_v0_1_1'))
from iso_validation_helpers import assert_inventory
manifest = json.loads((work / 'patcher_v0_1_1' / 'manifest.json').read_text(encoding='utf-8'))
rows = [{'path': r['path'], 'size': r['target_size'], 'sha256': r['target_sha256']} for r in manifest['files']]
views = assert_inventory(work / 'iso_compatibility_v1' / 'metadata_tail_简体中文.iso', rows)
print(json.dumps({'status': 'PASS', 'checked_files': len(rows), 'views': views}, ensure_ascii=False, indent=2))
