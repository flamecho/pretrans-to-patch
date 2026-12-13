raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import json
import zipfile
import UnityPy
WORK = Path(__file__).resolve().parents[1] / _ptp_config.value('input_915c774bb6')
with zipfile.ZipFile(WORK / 'repair_v0.7.0.zip') as z:
    for name in z.namelist():
        if name.endswith('resources.assets') or 'naninovel-ui_' in name:
            for obj in UnityPy.load(z.read(name)).objects:
                try:
                    tree = obj.read_typetree()
                except Exception:
                    continue
                if any(('characterlimit' in k.lower() for k in tree)):
                    print('INPUT', obj.path_id, {k: v for k, v in tree.items() if 'limit' in k.lower() or 'validation' in k.lower()})
                if obj.type.name == 'TextAsset' and tree.get('m_Name') == 'Script':
                    raw = tree['m_Script']
                    text = raw.decode('utf-8') if isinstance(raw, bytes) else raw
                    pairs = dict((line.split(':', 1) for line in text.splitlines() if ':' in line))
                    (WORK / 'requested_variables.json').write_text(json.dumps({k: v.strip() for k, v in pairs.items()}, ensure_ascii=False), encoding='utf-8')
                    print('VARIABLES', len(pairs), pairs.get('t_name'))
