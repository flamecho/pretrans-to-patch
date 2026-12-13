"""Add a separate lower-right shadow beneath the unchanged contour preview."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_c2377310ae as _ptp_config
from empty_common import *
from correct_effect_preview import read_font
from preview_continuous_outline import sentence_mask, round_expansion
from preview_a_wraparound import shifted, layer, compose
from PIL import Image, ImageDraw, ImageFont, ImageChops, ImageFilter
SHADOW_OFFSET = (1, 1)
SHADOW_ALPHA = 96
SHADOW_BLUR = 0.6

def make_shadow(contour):
    mask = contour.filter(ImageFilter.GaussianBlur(SHADOW_BLUR))
    mask = shifted(mask, *SHADOW_OFFSET)
    mask = mask.point([(value * SHADOW_ALPHA + 127) // 255 for value in range(256)])
    assert mask.getbbox() is not None
    assert mask.crop((0, 0, mask.width, 1)).getbbox() is None
    assert mask.crop((0, mask.height - 1, mask.width, mask.height)).getbbox() is None
    assert mask.crop((0, 0, 1, mask.height)).getbbox() is None
    assert mask.crop((mask.width - 1, 0, mask.width, mask.height)).getbbox() is None
    return mask

def compose_shadow(fill, contour, shadow, background):
    image = Image.new('RGBA', fill.size, (*background, 255))
    image = Image.alpha_composite(image, layer((0, 0, 0), shadow))
    image = Image.alpha_composite(image, layer((200, 200, 200), shifted(fill, 1, 1)))
    image = Image.alpha_composite(image, layer((128, 128, 128), contour))
    image = Image.alpha_composite(image, layer((255, 255, 255), fill)).convert('RGB')
    before = compose(fill, contour, background, True)
    for a, b, f, c in zip(before.get_flattened_data(), image.get_flattened_data(), fill.get_flattened_data(), contour.get_flattened_data()):
        if f == 255 or (f == 0 and c == 255):
            assert a == b
    return image

def main():
    previous = json.loads((DOC / 'A同色补全连续描边_预览_v1.json').read_text('utf8'))
    previous_image = Path(previous['preview'])
    assert sha(previous_image) == previous['preview_sha256']
    target = DOC / 'A连续描边加右下投影1px_预览_v3.png'
    report = DOC / 'A连续描边加右下投影1px_预览_v3.json'
    assert not target.exists() and (not report.exists())
    log('在上一版连续描边预览下增加独立右下投影：按用户要求右下1px、黑色96/255、0.6px柔化；字形、灰边与步长冻结，仅出新预览。')
    protected = {label: sha(RELEASES / row['baseline']) for label, row in TITLES.items()}
    assert all((protected[label] == row['baseline_sha256'] for label, row in TITLES.items()))
    source = DUAL / 'alpha8/full_native8_A_verified/sealed_readback/main/Media/resources.assets'
    assert sha(source) == previous['source_main_assets_sha256']
    actual = read_font(source, 4384)
    texts = previous['texts']
    masks = [sentence_mask(actual, text) for text in texts]
    assert [sha(mask.tobytes()) for mask in masks] == previous['sample_mask_sha256']
    contours, shadows = ([], [])
    for mask in masks:
        contour = ImageChops.lighter(round_expansion(mask, 1.0), mask)
        contour = ImageChops.lighter(contour, shifted(mask, -1, -1))
        contours.append(contour)
        shadows.append(make_shadow(contour))
    font_path = _ptp_config.value('input_45e5499c71')
    title_font = ImageFont.truetype(font_path, 23)
    label_font = ImageFont.truetype(font_path, 20)
    small_font = ImageFont.truetype(font_path, 16)
    canvas = Image.new('RGB', (1200, 830), 'white')
    draw = ImageDraw.Draw(canvas)
    draw.text((24, 16), '连续灰描边 + 右下轻投影', font=title_font, fill='#161c24')
    draw.text((24, 53), '保留上一版白色字形、连续灰边和字距，仅在最底层增加向右下偏移的投影。', font=small_font, fill='#444444')
    draw.text((24, 89), '白色背景', font=small_font, fill='#444444')
    draw.text((624, 89), '深色背景', font=small_font, fill='#444444')
    for row, add_shadow in enumerate([False, True]):
        y = 124 + row * 300
        draw.text((24, y), '上：上一版连续描边' if not add_shadow else '下：连续描边 + 右下投影', font=label_font, fill='#161c24')
        for col, background in enumerate([(255, 255, 255), (38, 43, 50)]):
            x = 24 + col * 600
            panel = Image.new('RGB', (552, 249), background)
            pictures = [compose_shadow(fill, contour, shadow, background) if add_shadow else compose(fill, contour, background, True) for fill, contour, shadow in zip(masks, contours, shadows)]
            panel.paste(pictures[0], (12, 3))
            panel.paste(pictures[0].resize((pictures[0].width * 2, pictures[0].height * 2), Image.Resampling.NEAREST), (12, 50))
            panel.paste(pictures[1], (12, 145))
            panel.paste(pictures[2], (12, 191))
            canvas.paste(panel, (x, y + 34))
            if col == 0:
                draw.rectangle((x, y + 34, x + 551, y + 282), outline='#e6e6e6', width=1)
    draw.text((24, 746), '投影：右下各偏移1个字库像素，黑色约38%不透明度，轻微柔化。每组包含原像素与2×放大。', font=small_font, fill='#444444')
    draw.text((24, 777), 'CPU 效果预览；尚未写入游戏补丁，未验证原生实现或实机效果。', font=small_font, fill='#444444')
    canvas.save(target)
    with Image.open(target) as readback:
        assert readback.mode == 'RGB' and readback.size == (1200, 830)
        readback.load()
    assert sha(previous_image) == previous['preview_sha256']
    for label, row in TITLES.items():
        assert sha(RELEASES / row['baseline']) == protected[label]
    save(report, dict(status='APPEARANCE_PREVIEW_CONTINUOUS_CONTOUR_PLUS_LOWER_RIGHT_SHADOW', preview=str(target), preview_sha256=sha(target), parent_preview=str(previous_image), parent_preview_sha256=previous['preview_sha256'], sample=texts[0], sample_characters=10, sample_mask_sha256=previous['sample_mask_sha256'], outline_masks_sha256=[sha(m.tobytes()) for m in contours], shadow_masks_sha256=[sha(m.tobytes()) for m in shadows], shadow_rgb=[0, 0, 0], shadow_alpha=SHADOW_ALPHA, shadow_offset_atlas_pixels=list(SHADOW_OFFSET), shadow_blur_atlas_pixels=SHADOW_BLUR, previous_white_fill_outline_masks_and_advances_unchanged=True, shadow_clipped=False, opaque_white_and_outline_colors_unchanged=True, native_code_or_font_written=False, original_8mib_native_implementation_verified=False, existing_release_hashes_unchanged=True, patch_published=False, runtime_tested=False, game_installed=False))
    log('连续描边+右下1px投影v3图片已回读通过：上一版字形掩码完全一致，投影独立在底层且无边缘裁切；旧预览、补丁与游戏文件均未修改。')
    print(target)
if __name__ == '__main__':
    main()
