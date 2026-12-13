"""Read-only Unity/Utage intake; no game or engine process is launched."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e88f288efb as _ptp_config
from collections import Counter
from pathlib import Path
import hashlib
import json
import sys
import zipfile
ROOT = Path(__file__).resolve().parent
SKILL = Path(_ptp_config.value('input_8df9bb8ac8'))
for folder in ('cp313-win_amd64', 'py3-none-any'):
    sys.path.insert(0, str(SKILL / 'dependencies/python' / folder))
import UnityPy
DATA = ROOT / 'source/The_Hand_of_the_Crownbearer_Data'

def dump(name, obj):
    (ROOT / 'analysis' / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf-8')

def inspect():
    report = []
    fonts = ROOT / 'analysis/original-fonts'
    fonts.mkdir(exist_ok=True)
    for path in DATA.glob('*'):
        if not path.is_file():
            continue
        env = UnityPy.load(str(path))
        stats = Counter()
        objects = []
        for obj in env.objects:
            stats[obj.type.name] += 1
            if obj.type.name in ('Font', 'TextAsset', 'MonoScript', 'Material'):
                value = obj.read()
                record = {'path_id': obj.path_id, 'type': obj.type.name, 'name': value.m_Name}
                if obj.type.name == 'Font':
                    tree = obj.read_typetree()
                    for key in tree:
                        if key not in ('m_FontData', 'm_CharacterRects', 'm_KerningValues'):
                            record[key] = tree[key]
                    record['character_rects'] = len(tree.get('m_CharacterRects', []))
                    blob = bytes(value.m_FontData or b'')
                    record['font_bytes'] = len(blob)
                    record['font_sha256'] = hashlib.sha256(blob).hexdigest()
                    record['font_data_file'] = None
                    if blob:
                        dest = fonts / f'{path.name}.{obj.path_id}.{value.m_Name}.font'
                        dest.write_bytes(blob)
                        record['font_data_file'] = str(dest.relative_to(ROOT))
                    dump(f'font-tree-{path.name}-{obj.path_id}.json', {k: v for k, v in tree.items() if k != 'm_FontData'})
                elif obj.type.name == 'TextAsset':
                    text = value.m_Script
                    if isinstance(text, bytes):
                        text = text.decode('utf-8', errors='replace')
                    record['text'] = text
                elif obj.type.name == 'MonoScript':
                    record.update({'class_name': value.m_ClassName, 'namespace': value.m_Namespace, 'assembly': value.m_AssemblyName})
                elif obj.type.name == 'Material':
                    tree = obj.read_typetree()
                    record['shader'] = tree.get('m_Shader')
                    record['properties'] = tree.get('m_SavedProperties')
                objects.append(record)
        report.append({'file': path.name, 'types': dict(stats), 'objects': objects, 'unity_versions': [asset.unity_version for asset in env.assets]})
    dump('unity-inventory.json', report)
    for file in report:
        print(file['file'], file['types'])
        for row in file['objects']:
            if row['type'] == 'Font':
                print('FONT', json.dumps(row, ensure_ascii=False))

def databases():
    records = []
    needle = ('冠を', '神の手', 'crownbearer', 'kamokate', 'かもかて', '冠持', '神之手', '冠神')
    root = Path(_ptp_config.value('input_2ac2eb2ba0'))
    for path in root.rglob('*'):
        if path.is_file() and path.suffix.lower() == '.zip':
            try:
                with zipfile.ZipFile(path) as archive:
                    names = archive.namelist()
                matches = [name for name in [path.name] + names if any((n in name.lower() for n in needle))]
                if matches:
                    records.append({'path': str(path), 'members': names, 'matches': matches})
            except zipfile.BadZipFile:
                records.append({'path': str(path), 'error': 'not a valid ZIP'})
    dump('translation-archive-search.json', records)
    print('DATABASE CANDIDATES', json.dumps(records, ensure_ascii=False))
if __name__ == '__main__':
    (ROOT / 'analysis').mkdir(exist_ok=True)
    if len(sys.argv) > 1 and sys.argv[1] == 'databases':
        databases()
    else:
        inspect()
