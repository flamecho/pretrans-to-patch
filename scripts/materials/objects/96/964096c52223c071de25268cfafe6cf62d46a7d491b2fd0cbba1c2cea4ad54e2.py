raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
from collections import Counter
import json
import sys
import zipfile
import UnityPy
from build_volonte_zh import translations, lookup
from unity_addressables_catalog import bundle_crc, extra_records
w = Path(__file__).resolve().parents[1] / _ptp_config.value('input_e0ee2b4bbb')
db, = Path(_ptp_config.value('input_3753fb24da')).glob('*魔女と亡霊*.zip')
tables = translations(db)
env = UnityPy.load(str(w / 'resources/Data/resources.assets'))
results = []
for obj in env.objects:
    if obj.type.name == 'TextAsset':
        d = obj.read_typetree()
        text = d['m_Script']
        if isinstance(text, bytes):
            text = text.decode('utf-8')
        if text.startswith('; Japanese <ja> to English <en>'):
            continue
        results.append({'id': obj.path_id, 'name': d['m_Name'], 'text': text})
        print('TEXTASSET', obj.path_id, d['m_Name'], len(text), repr(text[:200]))
        if d['m_Name'] == 'CharacterNames':
            for line in text.splitlines():
                if ':' not in line:
                    continue
                key, value = line.split(':', 1)
                value = value.strip()
                vals = lookup(value, tables, Counter())
                print('NAME', key, value, vals)
    elif obj.type.name == 'MonoBehaviour':
        try:
            d = obj.read_typetree()
        except Exception:
            continue
        if d.get('m_Name') == 'CustomVariablesConfiguration':
            print('VARIABLES', json.dumps(d, ensure_ascii=False))
(w / 'repair_managed_inventory.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
for p in (w / 'resources/Data/StreamingAssets/aa/Switch').glob('*.bundle'):
    print('ORIGINAL CRC', p.name, bundle_crc(p.read_bytes()), flush=True)
