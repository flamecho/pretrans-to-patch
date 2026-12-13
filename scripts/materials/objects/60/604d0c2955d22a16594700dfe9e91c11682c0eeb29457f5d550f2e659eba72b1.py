raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import json
import re
import sqlite3
import zipfile
from collections import defaultdict
import UnityPy
w = Path(__file__).resolve().parents[1] / _ptp_config.value('input_d77b38a0a5')
database, = Path(_ptp_config.value('input_33c5500cec')).glob('*魔女と亡霊*.zip')
with zipfile.ZipFile(database) as z:
    db = sqlite3.connect(':memory:')
    db.deserialize(z.read(next((n for n in z.namelist() if n.endswith('.sqlite')))))
    pairs = []
    for s, mt, orig in db.execute('select source,machineTrans,origin from artificialtrans'):
        tr = json.loads(mt or '{}').get('rengong')
        if tr:
            pairs.append((s, tr))
managed = json.loads((w / 'repair_managed_inventory.json').read_text('utf-8'))
char = next((r['text'] for r in managed if r['name'] == 'CharacterNames'))
script = next((r['text'] for r in managed if r['name'] == 'Script'))
default = dict((line.split(':', 1) for line in script.splitlines() if ':' in line))['t_name'].strip()
for line in char.splitlines() + ['default: ' + default]:
    k, s = line.split(':', 1)
    s = s.strip()
    if not re.search('[゠-ヿ]', s):
        continue
    examples = sorted(set(((a, b) for a, b in pairs if s in a)), key=lambda p: len(p[0]))[:5]
    print('NAME', k, s, json.dumps(examples, ensure_ascii=False))
for row in managed:
    if row['name'] == 'DefaultUI':
        (w / 'DefaultUI.txt').write_text(row['text'], encoding='utf-8')
rows = []

def walk(v, path):
    if isinstance(v, str):
        if re.search('[\u3040-ヿ一-鿿]', v) and len(v) < 500:
            yield (path, v)
    elif isinstance(v, dict):
        for k, a in v.items():
            yield from walk(a, path + [k])
    elif isinstance(v, list):
        for i, a in enumerate(v):
            yield from walk(a, path + [i])
paths = [w / 'resources/Data/resources.assets'] + list((w / 'resources/Data/StreamingAssets/aa/Switch').glob('*.bundle'))
for p in paths:
    if 'scripts_' in p.name:
        continue
    env = UnityPy.load(str(p))
    for o in env.objects:
        if o.type.name not in ('MonoBehaviour', 'TextAsset'):
            continue
        try:
            d = o.read_typetree()
        except Exception:
            continue
        if o.type.name == 'TextAsset':
            print('TA', p.name, o.path_id, d['m_Name'], repr(d['m_Script'][:100]))
            continue
        for path, s in walk(d, []):
            if path[-1] == 'm_Name':
                continue
            if any((k in path for k in ('m_GlyphTable', 'm_CharacterTable', 'references'))):
                continue
            rows.append({'file': str(p.relative_to(w / 'resources')), 'object': o.path_id, 'path': path, 'source': s})
(w / 'repair_ui_leaves.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
print('UI LEAVES', len(rows), 'UNIQUE', len(set((r['source'] for r in rows))))
for s in sorted(set((r['source'] for r in rows)), key=lambda x: (len(x), x)):
    print('UI', repr(s))
