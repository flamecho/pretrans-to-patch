"""B3: rerasterize the vector face with a thicker native-size outline."""
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from pathlib import Path
from datetime import datetime, timedelta, timezone
import collections
import hashlib
import json
import sys
W = Path(__file__).parent
sys.path[:0] = [str(W), _ptp_config.value('input_b477d944d0')]
from PIL import Image, ImageDraw, ImageFont
from garnet_font import Font, bake, palette_from_pair
from native_font_check import Native, check
OUT = W.parents[1] / 'outputs/garnet_cradle_psp'
SOURCE = Path(_ptp_config.value('input_55ce4f395a'))
SAMPLE = '世界時間主名前私心愛'
PARAMS = dict(size=16, baseline=22, outline=1.5, sample_scale=32, core_saturation=0.55, fill_gamma=0.85, minimum_fill_index=0)

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def statistics(font, palette):
    h = collections.Counter((i for c in SAMPLE for row in font.indices(c) for i in row))
    return dict(indices=dict(sorted(h.items())), pure_white_pixels=h[15], opaque_pixels=sum((v for k, v in h.items() if palette[k][3] == 255)), visible_pixels=sum((v for k, v in h.items() if palette[k][3] > 0)), fill_transition_pixels_5_to_8=sum((h[k] for k in range(5, 9))))

def native_line(font, palette):
    native = Native(font.data)
    image = Image.new('RGBA', (222, 27))
    for n, char in enumerate(SAMPLE):
        indices = native.decoded_cache_indices(char)
        assert indices == font.indices(char), char
        glyph = Image.new('RGBA', (len(indices[0]), len(indices)))
        glyph.putdata([palette[i] for row in indices for i in row])
        image.alpha_composite(glyph, (n * 22 + 1, 1))
    return image

def main():
    originals = [p for p in OUT.iterdir() if p.is_file() and any((f'_v{n}' in p.stem for n in (1, 2)))]
    originals += [W / 'font_original.uf', W / 'font_samples_v2/B2_Medium_white_core_16px.uf', SOURCE]
    protected = {str(p): sha(p) for p in originals}
    original = Font((W / 'font_original.uf').read_bytes())
    previous = Font((W / 'font_samples_v2/B2_Medium_white_core_16px.uf').read_bytes())
    elf = (W / 'EBOOT.elf').read_bytes()
    palette = palette_from_pair(elf[1062088:1062096])
    replacements = {}
    for char in SAMPLE:
        width, height, _, _ = original.record(original.index(char))
        replacements[char] = bake(char, SOURCE, width, height, palette, **PARAMS)
    samples = W / 'font_samples_v3'
    samples.mkdir(exist_ok=True)
    sample_path = samples / 'B3_Medium_outline_1p50_32x.uf'
    sample_path.write_bytes(original.replace_sample(replacements))
    revised = Font(sample_path.read_bytes())
    assert len(revised.data) == len(previous.data)
    allowed = set()
    for char in SAMPLE:
        width, height, length, offset = original.record(original.index(char))
        assert revised.record(revised.index(char)) == previous.record(previous.index(char))
        allowed.update(range(original.pixels + offset, original.pixels + offset + length))
    assert all((a == b or i in allowed for i, (a, b) in enumerate(zip(previous.data, revised.data))))
    old_stats = statistics(previous, palette)
    new_stats = statistics(revised, palette)
    assert new_stats['pure_white_pixels'] >= old_stats['pure_white_pixels']
    assert new_stats['opaque_pixels'] > old_stats['opaque_pixels']
    assert new_stats['visible_pixels'] > old_stats['visible_pixels']
    assert new_stats['fill_transition_pixels_5_to_8'] > 0
    native_check = check(sample_path, all_keys=True)
    image = Image.new('RGB', (1280, 990), '#f2f0eb')
    dr = ImageDraw.Draw(image)
    ui_path = _ptp_config.value('input_74fa58ae49')
    title = ImageFont.truetype(ui_path, 29)
    label = ImageFont.truetype(ui_path, 22)
    small = ImageFont.truetype(ui_path, 17)
    dr.text((36, 23), 'GARNET CRADLE PSP｜B3 加粗描边 · 重新栅格化', font=title, fill='#202c38')
    dr.text((36, 69), '同字比较：世 界 時 間 主 名 前 私 心 愛', font=label, fill='#263747')
    dr.text((36, 105), '从同一矢量字体重新生成白芯和圆形描边，采用更连续的边缘灰阶。', font=small, fill='#536273')
    variants = [('原版：游戏内嵌字库', original), ('上一版 B2：描边 1.25 px，16 倍栅格化', previous), ('修订 B3：描边 1.50 px，32 倍重新栅格化', revised)]
    for n, (text, font) in enumerate(variants):
        y = 148 + n * 218
        dr.text((38, y), text, font=label, fill='#202c38')
        dr.rounded_rectangle((38, y + 40, 1242, y + 203), radius=8, fill='#46505b')
        dr.text((54, y + 51), '1× 原生字格', font=small, fill='#e6e9eb')
        dr.text((337, y + 51), '4× 像素放大对照', font=small, fill='#e6e9eb')
        line = native_line(font, palette)
        enlarged = line.resize((line.width * 4, line.height * 4), Image.Resampling.NEAREST)
        image.paste(line, (58, y + 103), line)
        image.paste(enlarged, (334, y + 82), enlarged)
    dr.text((38, 820), '黑色描边加粗 20%，白芯亮度保留，补回细腻的抗锯齿过渡。', font=label, fill='#263747')
    dr.text((38, 861), '沿用思源宋体 SC Medium、16 px 字号、原字格与基线；实际字库小样已读回。', font=small, fill='#536273')
    dr.text((38, 896), '请结合左侧 1× 判断清晰度；右侧按像素放大用于检查边缘。静态预览，非游戏截图。', font=small, fill='#536273')
    dr.text((38, 931), '此阶段仅生成十字小样；正式汉化补丁仍等待字体效果确认。', font=small, fill='#536273')
    preview = OUT / 'B3加粗描边_重新栅格化_十字对比_v3.png'
    image.save(preview)
    now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    audit = dict(updated_at=now, candidate='B3', feedback='描边加粗，然后重新栅格化，有点粗糙', source_font=str(SOURCE), source_font_sha256=sha(SOURCE), parameters=PARAMS, previous_outline=1.25, outline_increase_percent=20, vector_rerasterized=True, previous_bitmap_used_as_raster_input=False, fill_and_outline_masks_separate=True, sample=SAMPLE, previous_B2=old_stats, revised_B3=new_stats, source_native_font_sha256=sha(W / 'font_original.uf'), sample_font_path=str(sample_path), sample_font_sha256=sha(sample_path), sample_fingerprints={c: revised.fingerprint(c) for c in SAMPLE}, native_verification=native_check, native_palette_unchanged=True, glyph_metrics_and_record_bytes_unchanged=True, non_sample_payload_unchanged=True, quantized_visible_clipping=False, primary_alpha_silhouette_changed='intentionally thicker outline', rejected_probe_outline_widths={'1.625': '3 of 10 sample glyphs have visible horizontal overflow', '1.75': '9 of 10 sample glyphs have visible horizontal overflow', '2.0': '10 of 10 sample glyphs have visible horizontal overflow'}, crop_or_squeeze_used=False, preview=str(preview), preview_sha256=sha(preview), protected_prior_files=protected, font_approval_received=False, formal_patch_built=False, runtime_tested=False)
    assert all((sha(p) == digest for p, digest in protected.items()))
    audit_path = OUT / 'B3加粗描边_字库核验_v3.json'
    audit_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    note = f"# B3 加粗描边与重新栅格化\n\n记录时间：{now}{_ptp_config.value('text_data_14445b67ae')}{new_stats['pure_white_pixels']}，B2 为 {old_stats['pure_white_pixels']}；\n  有色可见像素由 {old_stats['visible_pixels']} 增至 {new_stats['visible_pixels']}，\n  不透明像素由 {old_stats['opaque_pixels']} 增至 {new_stats['opaque_pixels']}{_ptp_config.value('text_data_31c00e2e87')}"
    note_path = OUT / 'B3加粗描边_说明_v3.md'
    note_path.write_text(note, encoding='utf8', newline='\n')
    manifest = [dict(name=p.name, bytes=p.stat().st_size, sha256=sha(p)) for p in (preview, audit_path, note_path)]
    (OUT / 'B3加粗描边_交付校验_v3.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    state = json.loads((W / 'project_state.json').read_text(encoding='utf8'))
    state.update(updated_at=now, phase='awaiting_revised_font_preview_approval', font_preview_version='v3', selected_family='B Medium; thicker outline and fresh rasterization requested', recommended_candidate='B3', approved_candidate=None, preview=str(preview), last_feedback=audit['feedback'])
    (W / 'project_state.json').write_text(json.dumps(state, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    for row in manifest:
        assert sha(OUT / row['name']) == row['sha256']
    print(json.dumps(dict(preview=str(preview), native_verification=native_check, previous=old_stats, revised=new_stats, protected_prior_files=len(protected)), ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
