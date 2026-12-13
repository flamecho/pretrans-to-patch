from collections import Counter
from io import BytesIO
import json
import sqlite3
import sys
from project import *
sys.path.insert(0, str(DEPS))
import UnityPy
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont

def main():
    env = UnityPy.load(str(WORK / 'psarc/Media/resources.assets'))
    types = Counter()
    scripts = WORK / 'scripts_by_id'
    layouts = WORK / 'layouts_by_id'
    scripts.mkdir(exist_ok=True)
    layouts.mkdir(exist_ok=True)
    records = []
    for obj in env.objects:
        if obj.type.name != 'TextAsset':
            continue
        data = obj.read()
        raw = data.m_Script
        if isinstance(raw, str):
            raw = raw.encode('utf-8', 'surrogateescape')
        is_script = raw.startswith(b'\xff\xfe')
        types['script' if is_script else 'binary'] += 1
        out = (scripts if is_script else layouts) / f"{obj.path_id}__{data.m_Name}{('.txt' if is_script else '.bin')}"
        if is_script:
            out.write_text(raw[2:].decode('utf-16-le'), encoding='utf-8')
        else:
            out.write_bytes(raw)
        records.append({'path_id': obj.path_id, 'name': data.m_Name, 'bytes': len(raw), 'carrier': 'script' if is_script else 'layout', 'path': str(out)})
    save(WORK / 'textasset_inventory.json', records)
    save(DURABLE / 'TextAsset对象核验.json', {'counts': dict(types), 'unique_names': len({r['name'] for r in records}), 'records': records})
    font_obj = next((o for o in env.objects if o.type.name == 'Font'))
    font = font_obj.read_typetree()
    tex_obj = next((o for o in env.objects if o.path_id == font['m_Texture']['m_PathID']))
    tex = tex_obj.read()
    image = tex.image.convert('RGBA')
    original = WORK / 'fonts_original'
    image.save(original / 'FOT-HUMMINGSTD-E_atlas.png')
    texture_meta = {k: v for k, v in tex_obj.read_typetree().items() if k not in {'image data', 'm_ImageData'}}
    save(original / 'atlas_metadata.json', texture_meta)
    sample = '春夏秋冬花月山水天地'
    glyphs = {g['index']: g for g in font['m_CharacterRects']}
    panel = Image.new('RGBA', (800, 220), (60, 70, 90, 255))
    draw = ImageDraw.Draw(panel)
    mapping = {}
    for index, character in enumerate(sample):
        glyph = glyphs[ord(character)]
        mapping[character] = glyph
        uv = glyph['uv']
        width, height = image.size
        box = (round(uv['x'] * width), round((1 - uv['y']) * height), round((uv['x'] + uv['width']) * width), round((1 - uv['y'] - uv['height']) * height))
        crop = image.crop(box)
        if glyph['flipped']:
            crop = crop.transpose(Image.Transpose.ROTATE_90)
        crop.save(original / f'glyph_{ord(character):04X}.png')
        panel.alpha_composite(crop.resize((crop.width * 3, crop.height * 3), Image.Resampling.NEAREST), (index * 79, 24))
        draw.text((index * 79 + 5, 4), f'{ord(character):04X}', fill='white')
        if glyph['flipped']:
            opposite = image.crop(box).transpose(Image.Transpose.ROTATE_270)
            panel.alpha_composite(opposite.resize((opposite.width * 3, opposite.height * 3), Image.Resampling.NEAREST), (index * 79, 125))
    panel.convert('RGB').save(original / 'native_glyph_probe.png')
    save(original / 'sample_glyphs.json', mapping)
    with sqlite3.connect(WORK / 'translation.sqlite') as con:
        rows = list(con.execute('SELECT id, source, machineTrans, origin FROM artificialtrans'))
    print('TextAssets', dict(types), 'font atlas', image.size, 'format', tex.m_TextureFormat, flush=True)
    print('SAMPLE GLYPHS', json.dumps(mapping, ensure_ascii=False), flush=True)
    print('TRANSLATION SAMPLES', json.dumps(rows[:15], ensure_ascii=False), flush=True)
    candidates = []
    required = set()
    for _, source, target, _ in rows:
        required.update(json.loads(target)['rengong'])
    for path in sorted((FONTS / 'chill-round-v3.200').glob('*.otf')):
        face = TTFont(path)
        cmap = face.getBestCmap()
        missing = sorted((c for c in required if not c.isspace() and ord(c) not in cmap))
        candidates.append({'path': str(path), 'sha256': sha(path), 'names': {str(n): face['name'].getDebugName(n) for n in (1, 2, 4, 6)}, 'weight': face['OS/2'].usWeightClass, 'cmap_characters': len(cmap), 'required_characters': len(required), 'missing': ''.join(missing)})
    save(DURABLE / '候选字体初步覆盖.json', candidates)
    print('CANDIDATES', json.dumps(candidates, ensure_ascii=False), flush=True)
    log(f"对象ID逐项导出核实：脚本{types['script']}个、界面二进制布局{types['binary']}个；主要原字体为FOT-HUMMINGSTD-E，22px、8206条字形，纹理{image.width}×{image.height}。已解码原字库并检查候选字体对整份译库的初步覆盖。")
if __name__ == '__main__':
    main()
