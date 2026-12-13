"""Rebuild approved native fonts, retaining the source atlas/stream contract."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import copy
import hashlib
import io
import json
from pathlib import Path
import sys
import time
import numpy as np
import UnityPy
from UnityPy.streams import EndianBinaryReader
from fontTools.ttLib import TTFont
from PIL import Image, ImageFont
WORK = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(WORK / 'scripts'), str(WORK.parent / 'tools'), str(WORK / 'dependencies')]
from audit_consumers import RELS, schemas, tree_for, leaves
from inspect_baseline import progress
from prepare_neo_zhisong_preview import corpus_chars
from prepare_font_preview import obj_find
from build_kamigami_patch import _sdf_glyph_bitmap
FONT = WORK / 'preview/user_neo_zhisong_bold_20261206_v2/font/KamigamiSerif-Medium.ttf'
OUT = WORK / 'font_built'
INPUT = WORK / 'frozen_v2'
CACHE = WORK / 'font_cache'

def sha(b):
    return hashlib.sha256(b).hexdigest()

def pack_shelves(rectangles, width=8192, height=4096):
    shelves = []
    result = {}
    y = 0
    for ch, w, h in sorted(rectangles, key=lambda r: (-r[2], -r[1], ord(r[0]))):
        choices = [(width - s['x'] - w, i) for i, s in enumerate(shelves) if s['height'] >= h and s['x'] + w <= width]
        if choices:
            _, index = min(choices)
            shelf = shelves[index]
        else:
            if y + h > height:
                return pack_rectangles(rectangles, width, height)
            shelf = {'x': 0, 'y': y, 'height': h}
            shelves.append(shelf)
            y += h
        result[ch] = (shelf['x'], shelf['y'])
        shelf['x'] += w
    return (result, y)

def pack_rectangles(rectangles, width, height):
    from rectpack import newPacker, SkylineBl, SkylineMwflWm, GuillotineBssfSas, SORT_AREA, SORT_LSIDE, SORT_SSIDE
    for algorithm, order in ((SkylineBl, SORT_LSIDE), (SkylineMwflWm, SORT_LSIDE), (GuillotineBssfSas, SORT_AREA), (SkylineMwflWm, SORT_SSIDE)):
        packer = newPacker(pack_algo=algorithm, sort_algo=order, rotation=False)
        packer.add_bin(width, height)
        for ch, w, h in rectangles:
            packer.add_rect(w, h, rid=ch)
        packer.pack()
        packed = packer.rect_list()
        print('packing', algorithm.__name__, len(packed), '/', len(rectangles), flush=True)
        if len(packed) == len(rectangles):
            return ({ch: (x, y) for _, x, y, w, h, ch in packed}, max((y + h for _, x, y, w, h, ch in packed)))
    raise ValueError('Native atlas capacity exceeded; no point-size/padding change allowed')

def repertoire(donors):
    required = corpus_chars()[0]
    for rel in RELS:
        env = UnityPy.load(str(INPUT / rel))
        for obj in env.objects:
            if obj.type.name == 'TextAsset':
                try:
                    tree = json.loads(obj.read().m_Script, strict=False)
                except (ValueError, TypeError):
                    continue
                for path, text in leaves(tree):
                    required.update(text)
            elif obj.type.name == 'MonoBehaviour':
                try:
                    tree = tree_for(obj, donors)
                except Exception:
                    continue
                for field in ('m_text', 'm_Text', 'pageTitle', 'initname', 'initnickname', 'playerdefaultname'):
                    if isinstance(tree.get(field), str):
                        required.update(tree[field])
    for row in json.loads((WORK / 'reports/native_supplements_applied.json').read_text(encoding='utf-8')):
        required.update(row['target'])
    required = {c for c in required if ord(c) >= 32 and c not in '㌣㌫㍊'}
    original = json.loads((WORK / 'reports/original_tmp_font.json').read_text(encoding='utf-8'))
    original_chars = {chr(r['m_Unicode']) for r in original['m_CharacterTable'] if r['m_Unicode'] >= 32}
    extras = {c for c in original_chars if 13312 <= ord(c) <= 40959 or 12352 <= ord(c) <= 12543 or 32 <= ord(c) <= 126 or (65281 <= ord(c) <= 65374)}
    return (required, required | extras, original_chars)

def make_atlas(characters, font_payload):
    CACHE.mkdir(exist_ok=True)
    face = ImageFont.truetype(io.BytesIO(font_payload), 48)
    superface = ImageFont.truetype(io.BytesIO(font_payload), 192)
    measured, blanks = ({}, {})
    for ch in sorted(characters):
        mask, bearing = face.getmask2(ch, mode='L', anchor='ls')
        im = Image.frombytes('L', mask.size, bytes(mask))
        bbox = im.getbbox()
        if bbox:
            measured[ch] = (mask.size, bearing, bbox, face.getlength(ch))
        else:
            blanks[ch] = face.getlength(ch)
    positions, used_height = pack_shelves([(ch, bb[2] - bb[0] + 20, bb[3] - bb[1] + 20) for ch, (_, _, bb, _) in measured.items()])
    alpha = Image.new('L', (8192, 4096), 0)
    glyphs, rows, rects = ([], [], [])
    for index, ch in enumerate(sorted(characters), 1):
        if ch in blanks:
            size, bearing, advance = ((0, 0), (0, 0), blanks[ch])
            x, y = (0, 0)
        else:
            logical_size, bearing, bb, advance = measured[ch]
            cache = CACHE / f'{ord(ch):06x}.png'
            if cache.exists():
                sdf = Image.open(cache).convert('L')
            else:
                sdf, size, orig_bearing, orig_advance = _sdf_glyph_bitmap(face, superface, ch, 10, 4)
                assert size == logical_size and orig_bearing == bearing and (orig_advance == advance)
                sdf = sdf.crop((bb[0], bb[1], sdf.width - (logical_size[0] - bb[2]), sdf.height - (logical_size[1] - bb[3])))
                sdf.save(cache)
            size = (bb[2] - bb[0], bb[3] - bb[1])
            bearing = (bearing[0] + bb[0], bearing[1] + bb[1])
            assert sdf.size == (size[0] + 20, size[1] + 20)
            x, y = positions[ch]
            alpha.paste(sdf, (x, 4096 - y - sdf.height))
            rects.append({'m_X': x, 'm_Y': y, 'm_Width': sdf.width, 'm_Height': sdf.height})
            x += 10
            y += 10
        glyphs.append({'m_Index': index, 'm_Metrics': {'m_Width': float(size[0]), 'm_Height': float(size[1]), 'm_HorizontalBearingX': float(bearing[0]), 'm_HorizontalBearingY': float(-bearing[1]), 'm_HorizontalAdvance': float(advance)}, 'm_GlyphRect': {'m_X': x, 'm_Y': y, 'm_Width': size[0], 'm_Height': size[1]}, 'm_Scale': 1.0, 'm_AtlasIndex': 0})
        rows.append({'m_ElementType': 1, 'm_Unicode': ord(ch), 'm_GlyphIndex': index, 'm_Scale': 1.0})
        if index % 500 == 0:
            progress(f'正式SDF字形已生成{index}/{len(characters)}；48px基准、10px距离场边距和原步长保持。')
    alpha.save(WORK / 'reports/final_sdf_atlas.png')
    (WORK / 'reports/final_sdf_tables.json').write_text(json.dumps({'glyphs': glyphs, 'characters': rows, 'used': rects, 'used_height': used_height}, ensure_ascii=False), encoding='utf-8')
    return (alpha, glyphs, rows, rects, used_height)

def main():
    font_payload = FONT.read_bytes()
    assert sha(font_payload) == '1d3d5733bf48cdcf6693f520367f29029c4aff9733d9e21f41d5263ab50c6c25'
    donors = schemas()
    required, characters, original_chars = repertoire(donors)
    with TTFont(io.BytesIO(font_payload)) as f:
        cmap = f.getBestCmap()
        missing = sorted((c for c in characters if ord(c) not in cmap))
    assert not missing, missing
    progress(f'正式字库覆盖集已冻结：实际文字/JSON超集{len(required)}种，含原版汉字/假名/输入字符共{len(characters)}种；cmap缺字0。开始保持原8192×4096图集重建。')
    alpha, glyphs, rows, rects, used_height = make_atlas(characters, font_payload)
    report = {'font_sha256': sha(font_payload), 'required_characters': len(required), 'sdf_characters': len(characters), 'missing': [], 'atlas': [8192, 4096], 'padding': 10, 'point_size': 48, 'used_height': used_height, 'omitted_unused_original_characters': ''.join(sorted(original_chars - characters)), 'custom_name_limit': '覆盖成品文字、原版汉字/全宽假名、ASCII及实际全角输入字符；不承诺任意Unicode姓名。', 'copies': [], 'runtime_tested': False}
    for rel in RELS:
        env = UnityPy.load(str(INPUT / rel))
        original = UnityPy.load(str(WORK / 'original' / rel))
        for obj in env.objects:
            if obj.type.name == 'Font':
                src = obj_find(original, obj.assets_file.name, obj.path_id).read_typetree()
                src['m_FontData'] = font_payload
                src['m_FontNames'] = ['Kamigami Serif', 'KamigamiSerif-Medium']
                obj.save_typetree(src)
                report['copies'].append({'bundle': rel, 'file': obj.assets_file.name, 'id': obj.path_id, 'kind': 'dynamic'})
            elif obj.type.name == 'MonoBehaviour':
                try:
                    src = tree_for(obj_find(original, obj.assets_file.name, obj.path_id), donors)
                except Exception:
                    continue
                if 'm_CharacterTable' not in src:
                    continue
                tree = copy.deepcopy(src)
                tree['m_GlyphTable'], tree['m_CharacterTable'] = (glyphs, rows)
                tree['m_UsedGlyphRects'], tree['m_FreeGlyphRects'] = (rects, [])
                tree['m_FontFeatureTable']['m_GlyphPairAdjustmentRecords'] = []
                tree['m_FaceInfo']['m_FamilyName'] = 'Kamigami Serif'
                tree['m_FaceInfo']['m_StyleName'] = 'Medium'
                obj.save_typetree(tree, nodes=obj.serialized_type.nodes or donors[obj.serialized_type.script_id.hex()])
                tid = src['m_AtlasTextures'][0]
                assert tid['m_FileID'] == 0
                tex_obj = obj_find(env, obj.assets_file.name, tid['m_PathID'])
                tex = obj_find(original, obj.assets_file.name, tid['m_PathID']).read_typetree()
                assert (tex['m_Width'], tex['m_Height'], tex['m_TextureFormat'], tex['m_IsPreProcessed']) == (8192, 4096, 1, False)
                raw_alpha = alpha.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes()
                stream = tex['m_StreamData']
                if stream['size']:
                    bundle = next(iter(env.files.values()))
                    member = stream['path']
                    old_reader = bundle.files[member]
                    data = bytearray(old_reader.bytes)
                    start, size = (stream['offset'], stream['size'])
                    assert size == len(raw_alpha)
                    data[start:start + size] = raw_alpha
                    new_reader = EndianBinaryReader(bytes(data))
                    new_reader.flags = old_reader.flags
                    bundle.files[member] = new_reader
                else:
                    tex['image data'] = raw_alpha
                tex_obj.save_typetree(tex)
                material = src['material']
                assert material['m_FileID'] == 0
                material_obj = obj_find(env, obj.assets_file.name, material['m_PathID'])
                material_obj.set_raw_data(obj_find(original, obj.assets_file.name, material['m_PathID']).get_raw_data())
                report['copies'].append({'bundle': rel, 'file': obj.assets_file.name, 'id': obj.path_id, 'kind': 'sdf', 'texture_id': tid['m_PathID']})
        path = OUT / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            raise FileExistsError(path)
        path.write_bytes(next(iter(env.files.values())).save(packer='lz4'))
        check = UnityPy.load(str(path))
        for row in [r for r in report['copies'] if r['bundle'] == rel]:
            check_obj = obj_find(check, row['file'], row['id'])
            if row['kind'] == 'dynamic':
                assert bytes(check_obj.read_typetree()['m_FontData']) == font_payload
            else:
                tree = tree_for(check_obj, donors)
                assert tree['m_CharacterTable'] == rows and tree['m_GlyphTable'] == glyphs
                img = obj_find(check, row['file'], row['texture_id']).read().image.convert('RGBA').getchannel('A')
                assert img.tobytes() == alpha.tobytes(), 'Alpha8 decoded orientation/content mismatch'
        progress(f'正式字库已保存并重新解码：{rel}；实际Alpha8像素/嵌入TTF回读一致。')
    (WORK / 'reports/font_production.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
if __name__ == '__main__':
    main()
