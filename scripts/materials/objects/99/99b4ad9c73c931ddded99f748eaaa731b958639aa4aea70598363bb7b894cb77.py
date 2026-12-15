from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import io, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from project import WORK, ROOT, DURABLE
sys.path.insert(0, str(WORK / 'font_dependencies'))
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont
WEIGHTS = ('L', 'M', 'B', 'EB')
SAMPLE = '永国，心月。雨…—学'
assert len(SAMPLE) == 10, (SAMPLE, len(SAMPLE))
BASE_DIR = WORK / 'build_v3'
OUT_DIR = WORK / 'build_v4' / 'candidate-fonts'
PREVIEW_DIR = DURABLE / '字体预览' / '标点位置_v4'
OUT_DIR.mkdir(parents=True, exist_ok=True)
PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
DROPS_PX = {'L': {'，': 12.0, '、': 11.0, '。': 11.5, '…': 1.5, '—': 3.5}, 'M': {'，': 12.0, '、': 11.0, '。': 11.5, '…': 1.0, '—': 3.5}, 'B': {'，': 11.0, '、': 12.0, '。': 11.5, '…': 2.0, '—': 4.5}, 'EB': {'，': 12.0, '、': 11.0, '。': 12.0, '…': 3.5, '—': 4.5}}

def move_glyph_down(glyph, glyf_table, delta):
    if glyph.isComposite():
        for component in glyph.components:
            if not component.flags & 2:
                raise ValueError('composite glyph uses point matching; cannot shift safely')
            component.y -= delta
    else:
        coords, end_points, flags = glyph.getCoordinates(glyf_table)
        for index, (x, y) in enumerate(coords):
            coords[index] = (x, y - delta)
        glyph.coordinates = coords
        glyph.endPtsOfContours = end_points
        glyph.flags = flags
    glyph.recalcBounds(glyf_table)

def make_candidate(weight):
    path = BASE_DIR / f'VinculumSansMN-{weight}.ttf'
    font = TTFont(path)
    cmap = font.getBestCmap()
    units = font['head'].unitsPerEm
    applied = {}
    for ch, pixels in DROPS_PX[weight].items():
        glyph_name = cmap.get(ord(ch))
        if not glyph_name or glyph_name == '.notdef':
            raise ValueError(f'missing punctuation glyph {ch!r} in {weight}')
        delta = round(pixels * units / 32)
        if glyph_name in applied:
            if applied[glyph_name] != delta:
                raise ValueError(f'shared glyph with conflicting vertical shifts: {glyph_name}')
            continue
        move_glyph_down(font['glyf'][glyph_name], font['glyf'], delta)
        applied[glyph_name] = delta
    output = OUT_DIR / f'VinculumSansMN-{weight}-punctuation-v4.ttf'
    font.save(output)
    return output

def draw_sample(image, x, baseline, font, color=(55, 52, 48)):
    draw = ImageDraw.Draw(image)
    cell = 48
    for i, ch in enumerate(SAMPLE):
        draw.text((x + i * cell + 8, baseline), ch, font=font, fill=color, anchor='ls')
    return x + len(SAMPLE) * cell

def ink_bbox_32(font, ch):
    sample = Image.new('L', (64, 64), 0)
    ImageDraw.Draw(sample).text((16, 32), ch, font=font, fill=255, anchor='ls')
    box = sample.getbbox()
    return [box[0] - 16, box[1] - 32, box[2] - 16, box[3] - 32] if box else None
label_font = ImageFont.truetype(str(ROOT / 'resources/fonts/LXGWWenKai-Regular.ttf'), 18)
font_blobs = {}
metrics = {}
row_h = 142
width = 48 + 10 * 48 + 48 + 10 * 48 + 50
height = 94 + 4 * row_h + 24
image = Image.new('RGB', (width, height), (250, 249, 245))
draw = ImageDraw.Draw(image)
draw.text((28, 24), '原版 NewRodin  /  候选霞鹜晰黑 MN', font=ImageFont.truetype(str(ROOT / 'resources/fonts/LXGWWenKai-Regular.ttf'), 25), fill=(44, 43, 41))
draw.text((28, 61), '10 字实际字形（含全角逗号、句号、双字省略号与破折号）｜字体大小 32 px', font=label_font, fill=(90, 86, 80))
col1 = 48
col2 = col1 + 10 * 48 + 48
for row, weight in enumerate(WEIGHTS):
    y = 94 + row * row_h
    baseline = y + 92
    draw.line((24, y + 29, width - 24, y + 29), fill=(225, 222, 215), width=1)
    draw.text((26, y + 4), f'{weight} 字重', font=label_font, fill=(82, 75, 68))
    original_path = WORK / 'font_preview' / f'FOT-NewRodinPro-{weight}.otf'
    candidate_path = make_candidate(weight)
    candidate_bytes = candidate_path.read_bytes()
    font_blobs[weight] = candidate_bytes
    orig_font = ImageFont.truetype(str(original_path), 32)
    cand_font = ImageFont.truetype(io.BytesIO(candidate_bytes), 32)
    draw.text((col1, y + 42), '原版', font=label_font, fill=(105, 100, 92))
    draw.text((col2, y + 42), '候选', font=label_font, fill=(105, 100, 92))
    draw.line((col1, baseline, col1 + 10 * 48, baseline), fill=(205, 201, 193), width=1)
    draw.line((col2, baseline, col2 + 10 * 48, baseline), fill=(205, 201, 193), width=1)
    draw_sample(image, col1, baseline, orig_font)
    draw_sample(image, col2, baseline, cand_font)
    per_char = {}
    for ch in '，、。…—':
        orig_box = ink_bbox_32(orig_font, ch)
        cand_box = ink_bbox_32(cand_font, ch)
        per_char[ch] = {'original_ink_bbox_32px': orig_box, 'candidate_ink_bbox_32px': cand_box, 'drop_px': DROPS_PX[weight][ch], 'candidate_advance': round(cand_font.getlength(ch), 3)}
    metrics[weight] = per_char
preview = PREVIEW_DIR / '原版与霞鹜标点位置对比_10字_v4.png'
image.save(preview)
report = {'sample': SAMPLE, 'sample_codepoints': [f'U+{ord(ch):04X}' for ch in SAMPLE], 'font_size_px': 32, 'weights': list(WEIGHTS), 'vertical_drops_px_at_32px': DROPS_PX, 'metrics': metrics, 'candidates': {w: str(OUT_DIR / f'VinculumSansMN-{w}-punctuation-v4.ttf') for w in WEIGHTS}, 'preview': str(preview), 'note': '基于当前已验收霞鹜字库轮廓，仅平移标点轮廓；不改变字宽、字号、字重、行距或其他字形。'}
(PREVIEW_DIR / '预览参数_v4.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(json.dumps({'preview': str(preview), 'candidate_fonts': {w: str(OUT_DIR / f'VinculumSansMN-{w}-punctuation-v4.ttf') for w in WEIGHTS}, 'drop_px': DROPS_PX, 'sample': SAMPLE}, ensure_ascii=False, indent=2))
