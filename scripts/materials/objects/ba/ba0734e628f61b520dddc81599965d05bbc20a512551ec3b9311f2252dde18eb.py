"""Independently read back native PNG samples and current-corpus raster bounds."""
import _ptp_source_config_06afedc74d as _ptp_config
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from inspect_original_fonts import NativeGlyphMap, glyph_box
WORK = Path(__file__).resolve().parent
OUT = WORK / 'previews' / 'v4'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def main():
    plan = json.loads((OUT / 'font_approval_plan.json').read_text('utf-8'))
    assert plan['patch_produced'] is False
    assert plan['approval_status'] == 'WAITING_USER'
    mapping = NativeGlyphMap((WORK / 'main.flat').read_bytes())
    sentence = '「春花秋月，天地山川……」'
    face_checks = []
    mixed = Image.new('RGB', (1450, 500), '#172537')
    draw = ImageDraw.Draw(mixed)
    label = ImageFont.truetype(_ptp_config.value('input_9a407a7923'), 22)
    title = ImageFont.truetype(_ptp_config.value('input_9a407a7923'), 30)
    draw.text((30, 15), '汉字与原版标点混排附核', font=title, fill='white')
    draw.text((30, 60), '取自已写入并回读的原生PNG字库；按储存字格并排，不代表游戏实际字距。', font=label, fill='#a5d8f3')
    for n, face in enumerate(plan['faces']):
        cell = face['cell']
        path = Path(face['sample_atlas'])
        assert sha(path.read_bytes()) == face['sample_atlas_sha256']
        original = Image.open(WORK / (face['native_face'] + '.bin')).convert('RGBA')
        restored = Image.open(path).convert('RGBA')
        assert original.size == restored.size == tuple(face['original_atlas_size'])
        assert len(face['native_records']) == 10
        for record in face['native_records']:
            box = glyph_box(record['index'], cell)
            tile = restored.crop(box)
            assert sha(tile.tobytes()) == record['rgba_sha256']
            assert list(tile.getchannel('A').getbbox()) == record['alpha_bbox']
        inverse = restored.copy()
        for record in face['native_records']:
            box = glyph_box(record['index'], cell)
            inverse.paste(original.crop(box), box)
        assert inverse.tobytes() == original.tobytes()
        source_font = Path(face['font_path'])
        assert sha(source_font.read_bytes()) == face['font_sha256']
        font = ImageFont.truetype(str(source_font), face['raster_size'])
        for record in face['han_raster_preflight']:
            margin = cell * 2
            canvas = Image.new('L', (cell * 5, cell * 5))
            x = margin + (cell - font.getlength(record['character'])) / 2
            ImageDraw.Draw(canvas).text((x, margin + face['common_baseline_y']), record['character'], font=font, fill=255, anchor='ls', stroke_width=0)
            b = canvas.getbbox()
            assert b and margin <= b[0] < b[2] <= margin + cell
            assert margin <= b[1] < b[3] <= margin + cell
            tile = canvas.crop((margin, margin, margin + cell, margin + cell))
            assert sha(tile.tobytes()) == record['alpha_sha256']
            assert list(tile.getbbox()) == record['alpha_bbox']
        assert len(face['han_raster_preflight']) == plan['required_han_characters']
        for char in plan['native_non_han_characters'] + plan['punctuation_sample']:
            index = mapping.glyph(int.from_bytes(char.encode('cp932'), 'big'))
            assert index is not None
            box = glyph_box(index, cell)
            assert restored.crop(box).tobytes() == original.crop(box).tobytes()
        for alias in face['visual_alias_sources']:
            box = glyph_box(alias['source_glyph_index'], cell)
            assert sha(original.crop(box).tobytes()) == alias['source_rgba_sha256']
        y = 120 + n * 185
        for offset, atlas, text in [(0, original, '原版'), (80, restored, '拟用')]:
            draw.text((30, y + offset + 10), face['native_face'] + ' ' + text, font=label, fill='#d0d9e5' if offset == 0 else '#91dfc4')
            for col, char in enumerate(sentence):
                index = mapping.glyph(int.from_bytes(char.encode('cp932'), 'big'))
                assert index is not None
                tile = atlas.crop(glyph_box(index, cell))
                mixed.paste(tile, (260 + col * cell, y + offset), tile.getchannel('A'))
        face_checks.append({'native_face': face['native_face'], 'sample_records': 10, 'han_raster_count': len(face['han_raster_preflight']), 'out_of_cell_ink': 0, 'all_unsampled_pixels_equal_original': True, 'non_han_pixels_equal_original': True})
    path = OUT / '两字体_汉字标点混排附核.png'
    assert not path.exists()
    mixed.save(path)
    previews = []
    for name in ['FONTMARU_原版与中文十字对比.png', 'FONTMIN_原版与中文十字对比.png', '两字体_标点与共同基线附核.png', '两字体_汉字标点混排附核.png']:
        path = OUT / name
        with Image.open(path) as image:
            image.verify()
        previews.append({'path': str(path), 'sha256': sha(path.read_bytes()), 'bytes': path.stat().st_size})
    report = {'status': 'PASS', 'scope': 'font style approval preview only', 'date': datetime.now(timezone(timedelta(hours=8))).isoformat(), 'plan_sha256': sha((OUT / 'font_approval_plan.json').read_bytes()), 'faces': face_checks, 'previews': previews, 'user_approval': 'pending', 'patch_produced': False, 'runtime_tested': False, 'remaining': ['UI/name new-character coverage', 'native display scale and halfwidth consumer analysis', 'full-font mapping and native readback', 'translation and semantic soft-wrap production']}
    (OUT / 'independent_preview_verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
