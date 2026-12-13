from __future__ import annotations
import _ptp_source_config_1756fec972 as _ptp_config
import json
import sqlite3
from pathlib import Path
from fontTools.ttLib import TTFont
import UnityPy
WORK = Path(__file__).resolve().parent
SKILL_PYDEPS = WORK / 'pydeps'
GAME_BUNDLE = WORK / 'update/Data/StreamingAssets/aa/Switch/prefab_assets_all_62cef09ff6766fb58fdb546acc742f85.bundle'
TRANSLATION_DB = Path(_ptp_config.value('input_e3d82bffbc'))
FONT_FILE = Path(_ptp_config.value('input_142ada3d33'))
PAIRS = [(26716, 27185), (24859, 29233), (35501, 35835), (22818, 26790), (27671, 27668), (38306, 20851), (22793, 21464), (20253, 20256), (39658, 21457), (23019, 23020)]

def main() -> None:
    env = UnityPy.load(str(GAME_BUNDLE))
    objects = {obj.path_id: obj for obj in env.objects}
    font_assets = []
    for obj in env.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        tree = obj.read_typetree()
        if 'm_CharacterTable' not in tree or 'm_GlyphTable' not in tree:
            continue
        character_map = {row.get('m_Unicode'): row.get('m_GlyphIndex') for row in tree['m_CharacterTable']}
        glyph_map = {row.get('m_Index'): row for row in tree['m_GlyphTable']}
        texture_ptrs = tree.get('m_AtlasTextures', [])
        texture_id = texture_ptrs[0].get('m_PathID') if texture_ptrs else None
        texture = objects.get(texture_id)
        texture_image = texture.read().image if texture else None
        pairs = []
        pixel_samples = {}
        for src_cp, dst_cp in PAIRS:
            glyph_id = character_map.get(src_cp)
            glyph = glyph_map.get(glyph_id)
            target = glyph_map.get(character_map.get(dst_cp)) if dst_cp in character_map else None
            row = {'source': f'U+{src_cp:04X}', 'target': f'U+{dst_cp:04X}', 'source_present': glyph is not None, 'target_present_in_native_face': target is not None}
            if glyph:
                rect = glyph['m_GlyphRect']
                row['glyph_index'] = glyph_id
                row['glyph_rect'] = rect
                row['metrics'] = glyph['m_Metrics']
                if texture_image:
                    x, y = (rect['m_X'], rect['m_Y'])
                    w, h = (rect['m_Width'], rect['m_Height'])
                    crop = texture_image.crop((x, texture_image.height - y - h, x + w, texture_image.height - y))
                    colors = crop.getcolors(maxcolors=1000000) or []
                    pixel_samples[f'U+{src_cp:04X}'] = {'mode': crop.mode, 'bbox': crop.getbbox(), 'most_common': sorted(colors, reverse=True)[:10]}
            pairs.append(row)
        face = tree.get('m_FaceInfo', {})
        font_assets.append({'name': tree.get('m_Name'), 'path_id': obj.path_id, 'family': face.get('m_FamilyName'), 'style': face.get('m_StyleName'), 'point_size': face.get('m_PointSize'), 'units_per_em': face.get('m_UnitsPerEM'), 'atlas_size': [tree.get('m_AtlasWidth'), tree.get('m_AtlasHeight')], 'atlas_padding': tree.get('m_AtlasPadding'), 'atlas_render_mode': tree.get('m_AtlasRenderMode'), 'character_count': len(tree['m_CharacterTable']), 'glyph_count': len(tree['m_GlyphTable']), 'texture': texture.peek_name() if texture else None, 'texture_mode': texture_image.mode if texture_image else None, 'samples': pairs, 'sample_pixel_data': pixel_samples})
    font = TTFont(FONT_FILE, lazy=True)
    cmap = font.getBestCmap() or {}
    name_table = font['name']
    name_records = {}
    for name_id in (1, 2, 3, 4, 5, 6):
        values = []
        for record in name_table.names:
            if record.nameID == name_id:
                try:
                    value = record.toUnicode()
                except Exception:
                    continue
                if value not in values:
                    values.append(value)
        name_records[str(name_id)] = values[:8]
    conn = sqlite3.connect(f'file:{TRANSLATION_DB.as_posix()}?mode=ro', uri=True)
    translations = set()
    for source, machine in conn.execute('SELECT source,machineTrans FROM artificialtrans'):
        target = json.loads(machine).get('rengong', '')
        translations.update(source)
        translations.update(target)
    conn.close()
    required = {ch for ch in translations if not ch.isspace()}
    missing = sorted((cp for cp in required if ord(cp) not in cmap))
    report = {'bundle': str(GAME_BUNDLE), 'candidate_font': str(FONT_FILE), 'candidate_font_sha256': __import__('hashlib').sha256(FONT_FILE.read_bytes()).hexdigest(), 'candidate_font_names': name_records, 'candidate_cmap_count': len(cmap), 'translation_database_distinct_chars': len(required), 'translation_database_missing_from_candidate': missing, 'translation_database_cmap_coverage': 1.0 if not required else (len(required) - len(missing)) / len(required), 'native_font_assets': font_assets, 'preview_pairs': [{'source': f'U+{src:04X}', 'target': f'U+{dst:04X}'} for src, dst in PAIRS]}
    out = WORK / 'font_probe.json'
    out.write_text(json.dumps(report, ensure_ascii=True, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'output': str(out), 'font_names': name_records, 'candidate_cmap_count': len(cmap), 'translation_database_distinct_chars': len(required), 'missing_candidate_chars': len(missing), 'missing_samples': [f'U+{ord(x):04X}' for x in missing[:30]], 'native_faces': [{'name': x['name'], 'family': x['family'], 'style': x['style'], 'point_size': x['point_size'], 'character_count': x['character_count'], 'sample_presence': [y['source_present'] for y in x['samples']]} for x in font_assets]}, ensure_ascii=True, indent=2))
if __name__ == '__main__':
    main()
