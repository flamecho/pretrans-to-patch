from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_50b437fb59 as _ptp_config
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import preview_font_rasterization_2026_12_02 as preview
from build_typography_v0_3_8 import BASE_PAYLOAD, PAYLOAD, REPORTS

def render(data: dict, text: str, font_size: float, tracking: float) -> Image.Image:
    zoom = 2.0
    scale = font_size / float(data['face']['m_PointSize']) * float(data['face']['m_Scale']) * zoom
    baseline = 100
    pen = 12.0
    placements = []
    for char in text:
        sdf, metric = preview.glyph_crop(data, char)
        width = float(metric['m_Width']) * scale
        height = float(metric['m_Height']) * scale
        left = pen + float(metric['m_HorizontalBearingX']) * scale
        top = baseline - float(metric['m_HorizontalBearingY']) * scale
        placements.append((sdf, left, top, width, height))
        pen += float(metric['m_HorizontalAdvance']) * scale + tracking * zoom
    canvas = Image.new('RGBA', (max(2, int(np.ceil(pen + 16))), 140))
    for sdf, left, top, width, height in placements:
        size = (max(1, round(width)), max(1, round(height)))
        field = np.asarray(sdf.resize(size, Image.Resampling.BILINEAR), dtype=np.float32)
        alpha = np.clip((field - 128) * data['gradient_scale'] / 127 * scale + 0.5, 0, 1)
        glyph = Image.new('RGBA', size, (242, 242, 246, 255))
        glyph.putalpha(Image.fromarray(np.rint(alpha * 255).astype(np.uint8)))
        canvas.alpha_composite(glyph, (round(left), round(top)))
    return canvas

def main() -> None:
    samples = [('名札中点', '0a7e4768858a7d93dfd4571e0c3ddff3.bundle', 'DFHSG9 SDF_advNameplate', '蒂尔凯特·哈尔姆肖', 32, 10), ('句号圆度', 'f9d31e422018fd73a8aeb2371a5e6b07.bundle', 'NotoSansJP-Regular SDF', 'OK。知道这么多就够了。', 42, 4), ('破折号位置', 'f9d31e422018fd73a8aeb2371a5e6b07.bundle', 'NotoSansJP-Regular SDF', '诶——！真拿你没办法', 42, 4)]
    canvas = Image.new('RGBA', (1650, 1130), (19, 21, 27, 255))
    draw = ImageDraw.Draw(canvas)
    heading = ImageFont.truetype(_ptp_config.value('input_312f0d56ed'), 23)
    label = ImageFont.truetype(_ptp_config.value('input_312f0d56ed'), 18)
    draw.text((24, 14), 'v0.3.8 实际资源图集静态对照：保留 1.16× 字形与水平步进', font=heading, fill='white')
    draw.text((24, 48), '依据TMP字形度量与原SDF图集近似采样；不是游戏截图，实际画面尚未验证。', font=label, fill=(180, 198, 215))
    y = 90
    for title, bundle, asset, text, size, tracking in samples:
        for version, payload in (('v0.3.7', BASE_PAYLOAD), ('v0.3.8', PAYLOAD)):
            font = preview.read_font(payload / 'romfs/Data/StreamingAssets/aa/Switch' / bundle, asset)
            image = render(font, text, size, tracking)
            draw.rounded_rectangle((16, y, 1634, y + 160), radius=8, fill=(31, 34, 41))
            draw.text((28, y + 8), f'{title} · {version}', font=label, fill=(175, 207, 228))
            canvas.alpha_composite(image, (28, y + 28))
            y += 170
    path = REPORTS / 'punctuation_comparison_2026-12-05_v0.3.8.png'
    canvas.convert('RGB').save(path)
    print(path, flush=True)
if __name__ == '__main__':
    main()
