"""AR PL SungtiL GB proposal: natural metrics, native sample write/readback.

This writes an isolated review resource only. It does not modify a release.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import copy
import io
import json
import re
import tarfile
import urllib.request
from datetime import datetime, timedelta, timezone
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont
from UnityPy.export.Texture2DConverter import image_to_texture2d
from analyze_resources import framework
from make_preview import decode, draw_line, font_image
from project import ROOT, WORK, REPORT, digest, file_sha, load, progress, save
FONT_DIR = ROOT / 'resources/fonts/文鼎PL简报宋'
PRIMARY = FONT_DIR / 'gbsn00lp.ttf'
FALLBACK = ROOT / 'resources/fonts/Kannagi_candidates_20261205/SourceHanSerifSC-Regular.otf'
LABEL = ROOT / 'resources/fonts/Kannagi_candidates_20261205/SourceHanSansSC-Regular.otf'
OUT = WORK / 'preview_v6_arpl'
REVISION = 'v6'
SAMPLE = '天地世界王子公主人心'
NUMBERS = '0123456789'
SUPPLEMENT = 'Agjpqy，。！？「」'
MISSING_SAMPLE = '凪咲榊紬麿啰焗瘆祂祐'
SENTENCE = '「雨停了，我们一起回家吧。」'
PARAMETERS = {'import_size': 28, 'body_reference_size': 52, 'cjk_raster': 27.0, 'latin_raster': 31.0, 'fallback_raster': 27.0, 'supersample': 8, 'cjk_baseline_shift': 0.0, 'latin_baseline_shift': 0.0, 'synthetic_bold': 0.0, 'baked_outline': 0.0, 'native_cjk_advance': 28.0, 'native_latin_advance': 14.0, 'per_character_ink_fit': False, 'origin_policy': 'natural bearing and a common baseline; center natural advance inside the native pen step'}
CMAP = TTFont(PRIMARY).getBestCmap()
FALLBACK_CMAP = TTFont(FALLBACK).getBestCmap()
FONT_CACHE = {}

def fetch(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'Kannagi-font-provenance/1.0'})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()

def retained(path, raw):
    if path.exists():
        assert path.read_bytes() == raw, path
    else:
        path.write_bytes(raw)
    return {'path': str(path), 'bytes': len(raw), 'sha256': digest(raw)}

def source_record():
    base = 'https://deb.debian.org/debian/pool/main/f/fonts-arphic-gbsn00lp/'
    dsc_name = 'fonts-arphic-gbsn00lp_2.11-16.dsc'
    archive_name = 'fonts-arphic-gbsn00lp_2.11.orig.tar.xz'
    dsc_path = FONT_DIR / dsc_name
    archive_path = FONT_DIR / archive_name
    dsc = dsc_path.read_bytes() if dsc_path.exists() else fetch(base + dsc_name)
    retained(dsc_path, dsc)
    checksum_section = dsc.decode('utf-8').split('Checksums-Sha256:\n', 1)[1].split('\n\n', 1)[0]
    expected, length = next(((h, int(n)) for h, n, name in re.findall('^ ([0-9a-f]{64}) (\\d+) (\\S+)$', checksum_section, re.MULTILINE) if name == archive_name))
    archive = archive_path.read_bytes() if archive_path.exists() else fetch(base + archive_name)
    assert len(archive) == length and digest(archive) == expected
    retained(archive_path, archive)
    with tarfile.open(fileobj=io.BytesIO(archive), mode='r:xz') as tf:
        member, = [m for m in tf.getmembers() if m.isfile() and m.name.lower().endswith('/gbsn00lp.ttf')]
        official_font = tf.extractfile(member).read()
        assert official_font == PRIMARY.read_bytes()
        notices = []
        for m in tf.getmembers():
            if m.isfile() and m.name.lower().endswith('arphicpl.txt'):
                language = m.name.rsplit('/', 2)[-2]
                notices.append(retained(FONT_DIR / f'ARPHICPL_original_{language}.TXT', tf.extractfile(m).read()))
    copyright_url = 'https://metadata.ftp-master.debian.org/changelogs/main/f/fonts-arphic-gbsn00lp/fonts-arphic-gbsn00lp_2.11-16_copyright'
    copyright_path = FONT_DIR / 'Debian_copyright_2.11-16.txt'
    copyright_raw = copyright_path.read_bytes() if copyright_path.exists() else fetch(copyright_url)
    retained(copyright_path, copyright_raw)
    font = TTFont(PRIMARY)
    record = {'primary': dict(retained(PRIMARY, official_font), family=font['name'].getDebugName(1), version=font['name'].getDebugName(5), weight=font['OS/2'].usWeightClass, cmap_count=len(CMAP), license='Arphic Public License', official_package='https://packages.debian.org/sid/fonts-arphic-gbsn00lp', original_archive=base + archive_name, archive_sha256=expected, independently_downloaded_font_matches_existing_bytes=True), 'licenses': notices, 'copyright': dict(retained(copyright_path, copyright_raw), url=copyright_url), 'fallback_proposal': {'path': str(FALLBACK), 'sha256': file_sha(FALLBACK), 'weight': 400, 'name': '思源宋体 SC Regular', 'license': 'SIL Open Font License 1.1', 'usage': 'Only characters absent from AR PL SungtiL GB; shown separately for approval', 'source': 'https://github.com/adobe-fonts/source-han-serif', 'approved': False}, 'checked_at': datetime.now(timezone(timedelta(hours=8))).isoformat()}
    save(FONT_DIR / '神凪_来源与授权_20261206.json', record)
    save(REPORT / '文鼎PL简报宋_来源与授权.json', record)
    return record

def rasterize(char, advance):
    fallback = ord(char) not in CMAP
    if fallback:
        assert ord(char) in FALLBACK_CMAP, char
    latin = ord(char) < 128
    size = PARAMETERS['fallback_raster'] if fallback else PARAMETERS['latin_raster'] if latin else PARAMETERS['cjk_raster']
    path = FALLBACK if fallback else PRIMARY
    supersample = PARAMETERS['supersample']
    key = (str(path), size, supersample)
    if key not in FONT_CACHE:
        FONT_CACHE[key] = ImageFont.truetype(str(path), round(size * supersample))
    font = FONT_CACHE[key]
    origin = (12.0, 40.0)
    natural_advance = font.getlength(char) / supersample
    x_offset = (advance - natural_advance) / 2.0
    y_offset = PARAMETERS['latin_baseline_shift'] if latin else PARAMETERS['cjk_baseline_shift']
    hi = Image.new('L', (64 * supersample, 72 * supersample))
    ImageDraw.Draw(hi).text(((origin[0] + x_offset) * supersample, (origin[1] - y_offset) * supersample), char, font=font, anchor='ls', fill=255, stroke_width=round(PARAMETERS['synthetic_bold'] * supersample), stroke_fill=255)
    image = hi.resize((64, 72), Image.Resampling.LANCZOS)
    box = image.getbbox()
    assert box and box[0] > 2 and (box[1] > 2) and (box[2] < 62) and (box[3] < 70), (char, box)
    box = (box[0] - 1, box[1] - 1, box[2] + 1, box[3] + 1)
    tile = image.crop(box)
    vert = {'x': float(box[0] - origin[0]), 'y': float(origin[1] - box[1]), 'width': float(tile.width), 'height': -float(tile.height)}
    return (tile, vert, fallback)

def main():
    OUT.mkdir(exist_ok=True)
    sources = source_record()
    env = framework(WORK / 'original/Data/data.unity3d')
    font_object, source, texture, source_atlas = font_image(env)
    original_map = {g['index']: g for g in source['m_CharacterRects']}
    missing_context = load(WORK / 'arpl_missing_context.json')
    required_missing = sorted(set(missing_context['dialogue_choice_missing']) | set(missing_context['ui_missing']))
    chars = ''.join(dict.fromkeys(SAMPLE + NUMBERS + SUPPLEMENT + MISSING_SAMPLE + SENTENCE + ''.join(required_missing)))
    candidate = copy.deepcopy(source)
    atlas = Image.new('L', (1024, 256))
    x, y, row_height = (2, 2, 0)
    records, expected, raster_metrics = ([], {}, {})
    for char in chars:
        advance = original_map.get(ord(char), {}).get('advance', 14.0 if ord(char) < 128 else 28.0)
        tile, vert, fallback = rasterize(char, advance)
        if x + tile.width + 2 > atlas.width:
            x, y, row_height = (2, y + row_height + 3, 0)
        assert y + tile.height + 2 < atlas.height
        atlas.paste(tile.transpose(Image.Transpose.FLIP_TOP_BOTTOM), (x, y))
        records.append({'index': ord(char), 'uv': {'x': x / atlas.width, 'y': 1 - y / atlas.height, 'width': tile.width / atlas.width, 'height': -tile.height / atlas.height}, 'vert': vert, 'advance': advance, 'flipped': False})
        expected[char] = digest(tile.tobytes())
        raster_metrics[char] = {'vert': vert, 'advance': advance, 'fallback': fallback}
        x += tile.width + 3
        row_height = max(row_height, tile.height)
    bold = PARAMETERS['synthetic_bold']
    bold_label = f'笔画加粗 +{bold:g}px' if bold else 'Regular 400'
    treatment_label = f'笔画加粗 +{bold:g}px / 不添加异色描边' if bold else '不额外加粗或描边'
    notice = f'Kannagi_ARPL_Preview_{REVISION}; rasterized AR PL SungtiL GB 2.11; 2026-12-06; fill embolden {bold:g}px; proposed missing glyphs from 思源宋体 SC Regular'
    candidate.update(m_Name=notice, m_FontNames=[f'Kannagi_ARPL_Preview_{REVISION}'], m_CharacterRects=records, m_KerningValues=[])
    font_object.save_typetree(candidate)
    td = texture.read_typetree()
    rgba = Image.new('RGBA', atlas.size, (255, 255, 255, 255))
    rgba.putalpha(atlas)
    encoded, fmt = image_to_texture2d(rgba, 1, texture.platform, td.get('m_PlatformBlob'))
    td.update(m_Width=atlas.width, m_Height=atlas.height, m_CompleteImageSize=len(encoded), m_TextureFormat=int(fmt), m_MipCount=1, **{'image data': encoded}, m_StreamData={'offset': 0, 'size': 0, 'path': ''})
    texture.save_typetree(td)
    blob = next(iter(env.files.values())).save(packer='original')
    native_path = OUT / 'sample_only.unity3d'
    native_path.write_bytes(blob)
    _, written, _, actual_atlas = font_image(framework(native_path))
    assert actual_atlas.tobytes() == atlas.tobytes()
    for char in chars:
        g, tile = decode(written, actual_atlas, char)
        assert digest(tile.tobytes()) == expected[char], char
        assert g['vert'] == raster_metrics[char]['vert']
    _, source, _, source_atlas = font_image(framework(WORK / 'original/Data/data.unity3d'))
    label_font = ImageFont.truetype(str(LABEL), 21)
    title_font = ImageFont.truetype(str(LABEL), 29)
    bg, fg = ('#f4f1e8', '#222222')
    reference = Image.new('RGB', (1180, 1135), bg)
    draw = ImageDraw.Draw(reference)
    draw.text((30, 15), '神凪ノ杜 五月雨綴り · 文鼎 PL 简报宋对照', font=title_font, fill=fg)
    draw.text((30, 60), f'原生预览字库写入后回读 · 原字距 / 共同基线 · {treatment_label}', font=label_font, fill='#555555')
    sections = [('汉字：原版 TsukuOldMin R／Greco 字库', source, source_atlas, SAMPLE, 108), (f'汉字：文鼎 PL 简报宋 {bold_label}', written, actual_atlas, SAMPLE, 260), ('数字：原版 Greco 字库', source, source_atlas, NUMBERS, 415), (f'数字：文鼎 PL 简报宋 {bold_label}（单独校准尺寸）', written, actual_atlas, NUMBERS, 560)]
    for text, data, image, string, yy in sections:
        draw.text((30, yy), text, font=label_font, fill=fg)
        draw_line(reference, data, image, string, (30, yy + 32), 2.8, fg, bg)
        draw.text((880, yy + 37), '图集原始像素尺寸', font=label_font, fill='#555555')
        draw_line(reference, data, image, string, (875, yy + 66), 1, fg, bg)
    draw.text((30, 715), '西文及标点：上原版 / 下文鼎 PL 简报宋', font=label_font, fill=fg)
    draw_line(reference, source, source_atlas, SUPPLEMENT, (30, 745), 1.4, fg, bg)
    draw_line(reference, written, actual_atlas, SUPPLEMENT, (30, 800), 1.4, fg, bg)
    draw.text((30, 870), '缺字拟补：下列十字仅用思源宋体 SC Regular 补齐（待确认）', font=label_font, fill='#774d20')
    draw_line(reference, written, actual_atlas, MISSING_SAMPLE, (30, 904), 2.1, fg, bg)
    draw.text((30, 1010), '连续句检查（使用文鼎 PL 简报宋的自然字形位置）', font=label_font, fill=fg)
    draw_line(reference, written, actual_atlas, SENTENCE, (30, 1042), 1.4, fg, bg)
    reference_path = OUT / '文鼎PL简报宋_十字对照.png'
    reference.save(reference_path)
    colors = Image.new('RGB', (1180, 630), bg)
    draw = ImageDraw.Draw(colors)
    draw.text((30, 15), f"黑字／白字对照 · 文鼎 PL 简报宋{('加粗版' if bold else '')}", font=title_font, fill=fg)
    draw.text((30, 60), '左原版 / 右拟用；正文 52 号参考；CPU 静态预览，尚未游戏实测', font=label_font, fill='#555555')
    for row, (pane_bg, ink) in enumerate([('#eeeae1', '#000000'), ('#34353a', '#ffffff')]):
        yy = 108 + row * 250
        draw.rectangle((15, yy, 1165, yy + 235), fill=pane_bg)
        for col, (data, image, text) in enumerate([(source, source_atlas, '原版'), (written, actual_atlas, f"文鼎 PL 简报宋{('加粗版' if bold else '')}")]):
            xx = 30 + col * 565
            draw.text((xx, yy + 8), text, font=label_font, fill=ink)
            draw_line(colors, data, image, SAMPLE, (xx - 10, yy + 40), 52 / 28, ink, pane_bg)
            draw_line(colors, data, image, NUMBERS, (xx - 10, yy + 130), 52 / 28, ink, pane_bg)
    colors_path = OUT / '文鼎PL简报宋_黑白对照.png'
    colors.save(colors_path)
    required = set((WORK / 'required_preflight_characters.txt').read_text('utf-8'))
    visible = {c for c in required if ord(c) >= 32 and c not in '\ufeff\u200b'}
    missing = sorted((c for c in visible if ord(c) not in CMAP))
    unresolved = [c for c in missing if ord(c) not in FALLBACK_CMAP]
    proof = {'sample': SAMPLE, 'sample_count': len(SAMPLE), 'digits': NUMBERS, 'primary_font': str(PRIMARY), 'primary_sha256': file_sha(PRIMARY), 'primary_style': f'文鼎 PL 简报宋 Regular 400, v2.11; {bold_label}', 'preview_revision': REVISION, 'parameters': PARAMETERS, 'native_resource': str(native_path), 'native_resource_sha256': digest(blob), 'sample_pixels': expected, 'glyph_metrics': raster_metrics, 'reopened_pixels_identical': True, 'visible_preflight_count': len(visible), 'primary_preflight_missing': missing, 'primary_missing_dialogue_choice': sorted(missing_context['dialogue_choice_missing']), 'primary_missing_ui': sorted(missing_context['ui_missing']), 'missing_glyph_fallback_proposed': '思源宋体 SC Regular 400, only absent characters', 'fallback_sample': MISSING_SAMPLE, 'unresolved_after_proposed_fallback': unresolved, 'font_sources': sources, 'approved': False, 'runtime_tested': False, 'release_created': False}
    save(OUT / '文鼎PL简报宋_预览校验.json', proof)
    for p in [reference_path, colors_path, OUT / '文鼎PL简报宋_预览校验.json']:
        (REPORT / p.name).write_bytes(p.read_bytes())
    progress(f"文鼎PL简报宋{REVISION}预览已生成并独立回读，{bold_label}{_ptp_config.value('text_data_ce7fa07630')}")
if __name__ == '__main__':
    main()
