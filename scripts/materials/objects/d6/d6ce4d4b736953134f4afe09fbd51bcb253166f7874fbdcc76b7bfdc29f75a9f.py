"""Read original Unity font payloads, native UI settings and local source text."""
from pathlib import Path
from collections import Counter
import csv
import hashlib
import io
import json
import sqlite3
import struct
import sys
import UnityPy
from fontTools.ttLib import TTFont
WORK = Path(__file__).resolve().parent
PREFAB = WORK / 'romfs/Data/StreamingAssets/prefab'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def dump(name, data):
    (WORK / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def main():
    font_records, text_records, effect_records = ([], [], [])
    faces = {}
    for path in sorted(PREFAB.glob('*.jp')):
        env = UnityPy.load(str(path))
        objects = list(env.objects)
        owners = {o.path_id: o.read_typetree().get('m_Name') for o in objects if o.type.name == 'GameObject'}
        scripts = {o.path_id: o.read_typetree() for o in objects if o.type.name == 'MonoScript'}
        rects = {o.read_typetree()['m_GameObject']['m_PathID']: o.read_typetree() for o in objects if o.type.name == 'RectTransform'}
        for obj in objects:
            if obj.type.name == 'Font':
                tree = obj.read_typetree()
                raw = bytes(tree['m_FontData'])
                identity = sha(raw)
                font = TTFont(io.BytesIO(raw))
                metadata = {str(index): sorted({n.toUnicode() for n in font['name'].names if n.nameID == index}) for index in (1, 2, 4, 6)}
                fonts_dir = WORK / 'original_fonts'
                fonts_dir.mkdir(exist_ok=True)
                filename = identity[:16] + ('.otf' if font.sfntVersion == 'OTTO' else '.ttf')
                target = fonts_dir / filename
                if target.exists():
                    assert target.read_bytes() == raw
                else:
                    target.write_bytes(raw)
                faces[identity] = {'file': str(target), 'bytes': len(raw), 'names': metadata, 'units_per_em': font['head'].unitsPerEm, 'weight': font['OS/2'].usWeightClass if 'OS/2' in font else None, 'glyph_count': len(font.getBestCmap()), 'font_sha256': identity}
                font_records.append({'bundle': path.name, 'serialized_file': obj.assets_file.name, 'path_id': obj.path_id, 'font_name': tree['m_Name'], 'font_names': tree['m_FontNames'], 'font_sha256': identity, 'native_settings': {k: v for k, v in tree.items() if k not in ('m_FontData', 'm_CharacterRects', 'm_KerningValues', 'm_CharacterInfo')}})
            elif obj.type.name == 'MonoBehaviour':
                tree = obj.read_typetree()
                game_object_id = tree.get('m_GameObject', {}).get('m_PathID', 0)
                script = scripts.get(tree.get('m_Script', {}).get('m_PathID', 0), {})
                class_name = script.get('m_ClassName', '')
                identity = {'bundle': path.name, 'path_id': obj.path_id, 'game_object': owners.get(game_object_id), 'script_class': class_name}
                if isinstance(tree.get('m_Text'), str):
                    record = {**identity, 'text': tree['m_Text'], 'font': tree.get('m_FontData'), 'color': tree.get('m_Color'), 'raycast': tree.get('m_RaycastTarget')}
                    rect = rects.get(game_object_id, {})
                    record['rect'] = {k: rect.get(k) for k in ('m_SizeDelta', 'm_AnchorMin', 'm_AnchorMax', 'm_AnchoredPosition', 'm_Pivot')}
                    text_records.append(record)
                if class_name in ('Outline', 'Shadow') or any((k in tree for k in ('m_EffectDistance', 'm_EffectColor'))):
                    effect_records.append({**identity, 'settings': tree})
    dump('font_inventory.json', {'faces': faces, 'copies': font_records, 'text_widgets': text_records, 'effects': effect_records})
    db = sqlite3.connect(f"file:{(WORK / 'translation.sqlite').as_posix()}?mode=ro", uri=True)
    columns = db.execute('pragma table_info(artificialtrans)').fetchall()
    count, = db.execute('select count(*) from artificialtrans').fetchone()
    sample = db.execute('select source,machineTrans from artificialtrans limit 5').fetchall()
    text_rows = []
    for path in sorted((WORK / 'romfs/Data/StreamingAssets').glob('*.csv')):
        rows = list(csv.DictReader(io.StringIO(path.read_text(encoding='utf-8-sig'))))
        text_rows.append({'file': path.name, 'fields': list(rows[0]) if rows else [], 'rows': len(rows), 'sample': rows[:4]})
    dump('translation_intake.json', {'database_rows': count, 'columns': columns, 'sample': sample, 'csv': text_rows})
    metadata = (WORK / 'romfs/Data/Managed/Metadata/global-metadata.dat').read_bytes()
    print(json.dumps({'font_faces': list(faces.values()), 'font_copies': len(font_records), 'text_widgets': len(text_records), 'effect_components': len(effect_records), 'font_sizes': Counter((str(t['font']) for t in text_records if t['game_object'] in ('MainText', 'NarrationText', 'NameText'))), 'sqlite_rows': count, 'metadata_version': struct.unpack_from('<I', metadata, 4)[0], 'unity_versions': sorted({str(o.assets_file.unity_version) for o in objects})}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
