"""Read actual emitted native atlas glyphs/materials and compare approved samples."""
import _ptp_source_config_dd3699d310 as _ptp_config
from pathlib import Path
import hashlib, json, struct, sys
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'font_layout')]
from source_inventory import ROOT
from font_preview import sample_original, shade, color
from verify_fonts import parse_face
import UnityPy
from PIL import Image, ImageDraw, ImageFont
OUT = ROOT / 'font_layout'

def main():
    evidence = json.loads((ROOT / 'preview/font_preview_evidence.json').read_text('utf8'))
    env = UnityPy.load(str(OUT / 'candidate/resources.assets'))
    obs = {o.path_id: o for o in env.objects}
    faces = {i: parse_face(obs[i].get_raw_data()) for i in (63, 64, 65, 66, 67, 68, 72)}
    alphas = {i: obs[f['texture'][1]].read().image.convert('RGBA').getchannel('A') for i, f in faces.items()}
    font = ImageFont.truetype(_ptp_config.value('input_cedb3823d2'), 17)
    small = ImageFont.truetype(_ptp_config.value('input_cedb3823d2'), 13)
    canvas = Image.new('RGB', (1155, 820), '#eef0f4')
    draw = ImageDraw.Draw(canvas)
    draw.text((20, 12), 'sideA v1.0.1  ·  正式候选字库与材质回读（非游戏截图）', font=font, fill='#172336')
    checked = []
    for row, profile in enumerate(evidence['profiles']):
        fid = profile['actual_glyph_font_id']
        face = faces[fid]
        mid = profile['material_id']
        mat = obs[mid].read_typetree()
        props = mat['m_SavedProperties']
        fl = dict(props['m_Floats'])
        co = dict(props['m_Colors'])
        grad = fl['_GradientScale']
        ratio = fl['_ScaleRatioA']
        material = dict(gradient=grad, dilate=fl['_FaceDilate'] * ratio * grad * 0.5, stroke=fl['_OutlineWidth'] * ratio * grad, face=color(co['_FaceColor']), outline=color(co['_OutlineColor']))
        assert abs(material['dilate'] - (profile['material_values']['dilate'] + profile['preview_bold_at_30'])) < 2e-06
        assert abs(material['stroke'] - profile['preview_stroke_at_30']) < 2e-06
        y = 52 + row * 92
        draw.text((20, y + 6), f"{profile['use']} · {profile['point_size']:g}", font=font, fill='#172336')
        draw.text((20, y + 33), f"霞鹜文楷 {profile['target_weight']} · 图集{face['texture'][1]}", font=small, fill='#345260')
        for col, entry in enumerate(profile['glyphs']):
            char = entry['character']
            gid = face['chars'][ord(char)]
            g = face['glyphs'][gid]
            sample = sample_original(alphas[fid], g, 5)
            image, dx, dy = shade(sample, profile['point_size'], material)
            x = 325 + 81 * col
            draw.rectangle((x, y, x + 79, y + 80), fill='#5f7081' if mid == 7 else '#354352')
            numeric = face['face_info'][-72:]
            asc, des = (struct.unpack_from('<f', numeric, 16)[0], struct.unpack_from('<f', numeric, 32)[0])
            base = y + round((80 - profile['point_size'] * (asc - des) / 30) * 0.5 + profile['point_size'] * asc / 30)
            canvas.paste(image, (x + 40 + dx, base + dy), image)
            checked.append(dict(profile=profile['use'], char=char, font=fid, gid=gid, material=mid, final_material_matches_approved_style=True))
    path = OUT / '正式字库样本回读.png'
    canvas.save(path, optimize=True)
    (OUT / 'render_acceptance.json').write_text(json.dumps(dict(runtime_tested=False, checked=len(checked), candidate_resources_sha256=hashlib.sha256((OUT / 'candidate/resources.assets').read_bytes()).hexdigest(), image_sha256=hashlib.sha256(path.read_bytes()).hexdigest(), glyphs=checked), ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(path, 'checked', len(checked))
if __name__ == '__main__':
    main()
