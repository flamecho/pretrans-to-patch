raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import hashlib, json
close = Path(_ptp_config.value('input_7066c75544'))
manifest_path = close / 'recycle-manifest.json'
m = json.loads(manifest_path.read_text('utf-8-sig'))
m['protected_paths'] = [p for p in m['protected_paths'] if '[PSV-JP]' not in p]
for row in m['protected_inventory']:
    st = Path(row['path']).stat()
    row['last_write_ticks'] = 621355968000000000 + st.st_mtime_ns // 100
manifest_path.write_text(json.dumps(m, ensure_ascii=False, indent=2) + '\n', 'utf-8')
manifest_path.with_suffix('.sha256').write_text(hashlib.sha256(manifest_path.read_bytes()).hexdigest() + '  recycle-manifest.json\n', 'ascii')
print('manifest target directories', [(r['path'], r['directories']) for r in m['targets']])
print('protected final package ticks', [(r['path'], r['last_write_ticks']) for r in m['protected_inventory']])
