"""Small native samples only: two new faces and an isolated alpha revision."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
import hashlib
import json
from native_font_check import Native, W
from garnet_font import Font, palette_from_pair
from smooth_palette_v7 import NativeSmooth, smooth_palette, describe_patch
from probe_reselect_v7 import FACES, SAMPLE
from raster_smooth_v7 import bake_smooth
from PIL import Image, ImageDraw, ImageFont
OUT = W.parents[1] / 'outputs/garnet_cradle_psp'
FOLDER = W / 'font_samples_v7'
SUPPLEMENT = '美紅「……」。、'
WRITTEN = ''.join(dict.fromkeys(SAMPLE + SUPPLEMENT))
PARAMETERS = dict(size=16, baseline=22, outline=1.5, scale=64, core_saturation=0.55, fill_gamma=0.85, x_offset=0)

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf8')

def original_palette(native):
    assert native.check_palettes() == 16
    raw = bytes(native.uc.mem_read(154140672 + 769 * 256, 64))
    return [tuple(raw[n:n + 4]) for n in range(0, 64, 4)]

def verify_native(path, smooth):
    font = Font(path.read_bytes())
    native = (NativeSmooth if smooth else Native)(font.data)
    if smooth:
        palette_proof = native.check_palettes()
        assert palette_proof['native_palette_variants_verified'] == 16
    else:
        palette_proof = {'native_palette_variants_verified': native.check_palettes()}
    raw = bytes(native.uc.mem_read(154140672 + 769 * 256, 64))
    palette = [tuple(raw[n:n + 4]) for n in range(0, 64, 4)]
    for key, index in font.mapping.items():
        assert native.lookup(key) == (1, font.record(index)[:2]), hex(key)
    for key in (0, 31, 127, 33087, 65535):
        if key not in font.mapping:
            assert native.lookup(key) == (0, (27, 27))
    glyphs = {}
    for char in WRITTEN:
        indices = native.decoded_cache_indices(char)
        assert indices == font.indices(char), char
        image = Image.new('RGBA', (len(indices[0]), len(indices)))
        image.putdata([palette[index] for row in indices for index in row])
        assert image.getbbox(), char
        glyphs[char] = image
    verification = dict(native_lookup_keys=len(font.mapping), negative_lookup_controls=True, native_cache_verified_characters=WRITTEN, palette_proof=palette_proof, palette_rgba_from_native_memory=palette, runtime_tested=False, game_launched=False)
    return (font, palette, glyphs, verification)

def glyph_row(glyphs, chars, step=22):
    result = Image.new('RGBA', (len(chars) * step + 2, 27))
    for n, char in enumerate(chars):
        result.alpha_composite(glyphs[char], (n * step + 1, 1))
    return result

def counts(font, palette):
    histogram = Counter((index for c in SAMPLE for row in font.indices(c) for index in row))
    return dict(indices=dict(sorted(histogram.items())), pure_white_pixels=histogram[15], solid_outline_pixels=histogram[4], edge_alpha_levels=sorted({palette[i][3] for i in range(5)}), partial_edge_pixels=sum((histogram[i] for i in range(5) if 0 < palette[i][3] < 255)))

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    FOLDER.mkdir(exist_ok=True)
    prefix = '字体重选与顺滑描边'
    expected = [OUT / f'{prefix}_白底十字对比_v7.png', OUT / f'{prefix}_说明_v7.md', OUT / f'{prefix}_核验_v7.json', OUT / f'{prefix}_文件校验_v7.json']
    if any((path.exists() for path in expected)) or list(FOLDER.glob('*.uf')):
        raise FileExistsError('Keep existing v7 artifacts; use a new revision for any rerun.')
    protected_paths = [p for p in OUT.iterdir() if p.is_file()]
    protected_paths += [W / 'font_original.uf', W / 'EBOOT.elf', *FACES.values()]
    protected_paths += [p for p in W.glob('font_samples*/*.uf') if p.is_file()]
    protected = {str(path): sha(path) for path in protected_paths}
    original_path = W / 'font_original.uf'
    original = Font(original_path.read_bytes())
    elf = (W / 'EBOOT.elf').read_bytes()
    old_palette = palette_from_pair(elf[1062088:1062096])
    new_palette = smooth_palette(elf[1062088:1062096])
    rows = []
    for title, path in [('原版｜游戏内嵌字库 · 原调色板', original_path), ('B4｜此前的字体及描边 · 原调色板', W / 'font_samples_v4/B4_Medium_outline_terminal_aa.uf')]:
        font, palette, glyphs, verification = verify_native(path, False)
        assert palette == old_palette
        rows.append(dict(title=title, id='Original' if path == original_path else 'B4', font=font, palette=palette, glyphs=glyphs, verification=verification, path=path))
    audits = {}
    titles = {'B-Smooth': 'B-Smooth｜原 B 字体 · 新描边过渡', 'N1': 'N1｜霞鹜新致宋 屏显版 · 新描边过渡', 'N2': 'N2｜源流明朝 Medium · 新描边过渡'}
    for candidate in ('B-Smooth', 'N1', 'N2'):
        path = FACES[candidate]
        replacements = {}
        raster_proofs = {}
        for char in WRITTEN:
            width, height, _, _ = original.record(original.index(char))
            raw, proof = bake_smooth(char, path, width, height, new_palette, **PARAMETERS)
            replacements[char] = raw
            raster_proofs[char] = proof
        sample_path = FOLDER / f'{candidate}_five_level_edge_sample.uf'
        sample_path.write_bytes(original.replace_sample(replacements))
        font, palette, glyphs, verification = verify_native(sample_path, True)
        assert palette == new_palette
        allowed = set()
        for char in WRITTEN:
            index = original.index(char)
            assert font.record(index) == original.record(index)
            width, height, length, offset = original.record(index)
            allowed.update(range(original.pixels + offset, original.pixels + offset + length))
        assert len(font.data) == len(original.data)
        assert all((a == b or n in allowed for n, (a, b) in enumerate(zip(original.data, font.data))))
        rows.append(dict(title=titles[candidate], id=candidate, font=font, palette=palette, glyphs=glyphs, verification=verification, path=sample_path))
        audits[candidate] = dict(source_font=str(path), source_font_sha256=sha(path), sample_font=str(sample_path), sample_font_sha256=sha(sample_path), parameters=PARAMETERS, raster_proofs=raster_proofs, fresh_vector_raster=True, downsample='BOX exact area coverage', no_post_raster_pixel_cleanup=True, no_preview_image_filtering=True, no_squeeze_or_clipped_pixels=True, padded_quantized_bounds_passed=True, glyph_metadata_preserved=True, non_sample_payload_unchanged=True, sample_fingerprints={c: font.fingerprint(c) for c in WRITTEN}, statistics=counts(font, palette), native_verification=verification)
        print(f'{candidate}: written sample and native readback passed', flush=True)
    image = Image.new('RGB', (1280, 1390), 'white')
    draw = ImageDraw.Draw(image)
    ui = _ptp_config.value('input_bf8eb9644f')
    title_font, label, small = [ImageFont.truetype(ui, size) for size in (29, 22, 17)]
    draw.text((36, 22), 'GARNET CRADLE PSP｜顺滑描边与字体重选', font=title_font, fill='#202c38')
    draw.text((36, 68), '同字比较：世 界 時 間 主 名 前 私 心 愛', font=label, fill='#263747')
    draw.text((36, 107), '白色字芯＋1.50 px 圆形描边；后三行采用更均匀的五档边缘透明度。', font=small, fill='#536273')
    for n, row in enumerate(rows):
        y = 150 + n * 217
        draw.text((38, y), row['title'], font=label, fill='#202c38')
        draw.rounded_rectangle((38, y + 37, 1242, y + 201), radius=8, fill='white', outline='#d9dee3', width=1)
        draw.text((54, y + 49), '1× 原生字格', font=small, fill='#536273')
        draw.text((337, y + 49), '4× 最近邻像素放大', font=small, fill='#536273')
        line = glyph_row(row['glyphs'], SAMPLE)
        image.paste(line, (58, y + 97), line)
        enlarged = line.resize((line.width * 4, line.height * 4), Image.Resampling.NEAREST)
        image.paste(enlarged, (334, y + 80), enlarged)
    draw.text((38, 1248), '先看 1× 的清晰度，再比较 4× 的曲线、转角和白色笔画。', font=label, fill='#263747')
    draw.text((38, 1292), '实际 UF 小样经原生函数读回；分字排放留白不代表游戏字距。静态预览，非游戏截图。', font=small, fill='#536273')
    draw.text((38, 1326), '仅制作小样，未替换游戏文件。最终补译字符及全字库边界将在确认方案后继续核验。', font=small, fill='#536273')
    preview_path = expected[0]
    image.save(preview_path)
    with Image.open(preview_path) as reopened:
        assert reopened.size == image.size and reopened.getpixel((0, 0)) == (255, 255, 255)
    now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    coverage = json.loads((W / 'font_coverage_v7.json').read_text(encoding='utf8'))
    assert all((not check['missing'] for face in coverage.values() for check in face['sets'].values()))
    audit = dict(updated_at=now, status='awaiting_user_font_preview_choice', user_feedback='描边不能再顺滑一些了吗 要不换个字体吧', preview=str(preview_path), preview_sha256=sha(preview_path), ten_character_sample=SAMPLE, written_sample_characters=WRITTEN, font_source_and_coverage=coverage, source_manifest=json.loads((W / 'font_sources_v7.json').read_text(encoding='utf8')), palette_change=describe_patch(), candidates=audits, references={row['id']: dict(path=str(row['path']), sha256=sha(row['path']), native_verification=row['verification']) for row in rows[:2]}, important_sample_limitation='Samples are not deployable fonts. Only the listed glyphs use the new palette. Entire final font must be consistently rebaked after approval; do not use unconverted original glyphs with newly visible index 1.', remaining_font_checks=['Final supplemental Chinese character coverage', 'Whole-font padded quantized bounds', 'Narrow Latin/digit outlines and descender accommodation without clipping or reducing nominal font size', 'All-palette color behavior on final rebaked font', 'Approved sample byte identity in final resource'], protected_prior_files=protected, source_inputs_unchanged=True, formal_patch_built=False, font_approval_received=False, runtime_tested=False)
    assert all((sha(path) == digest for path, digest in protected.items()))
    write_json(expected[2], audit)
    note = f"# 字体重选与顺滑描边 v7\n\n记录：{now}。仍处于字体效果确认阶段，没有制作正式补丁或完整替换字库。\n\n## 本次对比\n\n白底图按顺序展示原版、B4、B-Smooth、N1、N2；每行均为相同十字“{SAMPLE}{_ptp_config.value('text_data_bf4cd2618f')}{WRITTEN}{_ptp_config.value('text_data_b78373a5ea')}"
    expected[1].write_text(note, encoding='utf8', newline='\n')
    manifest = [dict(name=path.name, bytes=path.stat().st_size, sha256=sha(path)) for path in expected[:3]]
    write_json(expected[3], manifest)
    for entry in manifest:
        assert sha(OUT / entry['name']) == entry['sha256']
    state_path = W / 'project_state.json'
    state = json.loads(state_path.read_text(encoding='utf8'))
    state.update(updated_at=now, phase='awaiting_reselected_font_preview_approval', font_preview_version='v7', recommended_candidate=None, approved_candidate=None, preview=str(preview_path), preview_white_background=str(preview_path), last_feedback=audit['user_feedback'], selected_family='Comparing B-Smooth, N1 LXGW Neo ZhiSong Screen, N2 GenRyu Medium', proposed_edge_palette='five alpha levels; CPU-only proof; requires final full font rebake', formal_patch_built=False, runtime_tested=False)
    write_json(state_path, state)
    print(json.dumps(dict(preview=str(preview_path), candidates=list(audits), sample_glyphs_per_face=len(WRITTEN), protected_files=len(protected), font_approval_received=False, formal_patch_built=False), ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
