from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_80e860080d as _ptp_config
import json
import math
import sys
import zipfile
from collections import Counter
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, _ptp_config.value('input_b61f283aea'))
sys.path.insert(0, _ptp_config.value('input_6fe3e4f405'))
sys.path.insert(0, str(Path(__file__).resolve().parent / 'pydeps'))
from bws_ffu_font import coverage_palette, glyph, read_uf, utf8key
from cpk import CPK
import bwolves_extract as bws
WORK = Path(__file__).resolve().parent
ASSETS = WORK / 'font_assets'
PATCH = WORK / 'current_patch'
FONTS = Path(_ptp_config.value('input_b5afc18152'))
OUT = WORK / 'BWS_实际字库十字对照_修订版_20261203.png'
AUDIT_OUT = WORK / 'font_preview_audit_revision.json'
OVERVIEW = WORK / 'font_asset_inventory.json'
SAMPLES = 10
SCALE = 2
BG = (250, 248, 244, 255)
INK = (28, 30, 34)
LABEL = (58, 62, 72)
RULE = (220, 216, 207)
FONT_ROWS = [('原版 msgfont.ffu', 'original_msg'), ('当前 v1.0.0 补丁：文楷 Regular', 'current_msg'), ('文鼎PL简报宋｜32 px 重栅格 + 0.5 px 加粗｜加深墨色', 'wending_half_raster')]
FONT_PATHS = {'wending_regular': FONTS / '文鼎PL简报宋' / 'gbsn00lp.ttf', 'jinshu_regular': FONTS / '寒蝉锦书宋' / 'ChillJinshuSongCCRegular.otf', 'jinshu_medium': FONTS / '寒蝉锦书宋' / 'ChillJinshuSongCCMedium.otf', 'jinshu_bold': FONTS / '寒蝉锦书宋' / 'ChillJinshuSongCCBold.otf'}
SYS_ROWS = [('原版 sysfont.ffu', 'original_sys'), ('当前 v1.0.0 补丁：文楷 Regular', 'current_sys'), ('寒蝉锦书宋 CC Bold｜29 px（再缩小）', 'jinshu_bold_small')]

def cp932_key(char: str) -> int:
    return int.from_bytes(char.encode('cp932'), 'big')

def alpha_bitmap(font, char: str, key: int | None=None) -> tuple[int, int, bytes]:
    if key is None:
        key = utf8key(char)
    index = font.mapping[key]
    width, height, packed = font.glyphs[index]
    stride = (width + 7) // 8 * 8
    palette = []
    if font.prefix:
        palette = [tuple(font.prefix[8 + 4 * i:12 + 4 * i]) for i in range(16)]
    pixels = bytearray()
    for row in range(height):
        row_pixels = []
        for byte in packed[row * (stride // 2):(row + 1) * (stride // 2)]:
            for sample in (byte >> 4, byte & 15):
                if palette:
                    alpha = palette[sample][3]
                else:
                    alpha = sample * 17
                row_pixels.append(alpha)
        pixels.extend(row_pixels[:width])
    return (width, height, bytes(pixels))

def font_crop(font, char: str, encoding: str) -> tuple[int, int, bytes]:
    key = utf8key(char) if encoding == 'utf-8' else cp932_key(char)
    return alpha_bitmap(font, char, key)

def candidate_crop(font_path: Path, char: str, cell_h: int, baseline: int, palette: bytes):
    face_size, baseline = {37: (31, 30), 45: (37, 36)}[cell_h]
    face = ImageFont.truetype(str(font_path), face_size)
    return glyph(face, char, cell_h, baseline, palette=palette)

def rgba_from_alpha(width: int, height: int, alpha: bytes) -> Image.Image:
    ink = Image.new('RGBA', (width, height), (*INK, 0))
    ink.putalpha(Image.frombytes('L', (width, height), alpha))
    return ink

def packed_to_alpha(width: int, height: int, packed: bytes, palette: bytes) -> bytes:
    stride = (width + 7) // 8 * 8
    out = bytearray()
    palette_alpha = [palette[8 + 4 * i + 3] for i in range(16)] if palette else [i * 17 for i in range(16)]
    row_bytes = stride // 2
    for row in range(height):
        row_pixels = []
        for value in packed[row * row_bytes:(row + 1) * row_bytes]:
            row_pixels.extend((palette_alpha[value >> 4], palette_alpha[value & 15]))
        out.extend(row_pixels[:width])
    return bytes(out)

def glyph_tile(width: int, height: int, alpha: bytes, tile_w: int, ink: tuple[int, int, int]=INK) -> Image.Image:
    ink_color = Image.new('RGBA', (width, height), (*ink, 0))
    ink_color.putalpha(Image.frombytes('L', (width, height), alpha))
    canvas = Image.new('RGBA', (tile_w, height), BG)
    x = max(0, (tile_w - width) // 2)
    canvas.alpha_composite(ink_color, (x, 0))
    return canvas.resize((tile_w * SCALE, height * SCALE), Image.Resampling.NEAREST)

def half_pixel_stroke_glyph(font_path: Path, char: str, cell_h: int, baseline: int, palette: bytes, font_size: int) -> tuple[int, int, bytes]:
    """Rasterize at 2x with a 1px outline, then reduce to a 0.5px game stroke."""
    factor = 2
    face = ImageFont.truetype(str(font_path), font_size * factor)
    left, top, right, bottom = face.getbbox(char, anchor='ls', stroke_width=1)
    origin = max(0, -left)
    natural_width = max(1, origin + math.ceil(face.getlength(char)), origin + right)
    assert -baseline * factor <= top
    assert baseline * factor + bottom <= cell_h * factor
    rendered = Image.new('L', (natural_width, cell_h * factor))
    ImageDraw.Draw(rendered).text((origin, baseline * factor), char, font=face, fill=255, anchor='ls', stroke_width=1, stroke_fill=255)
    width = max(1, math.ceil(natural_width / factor))
    reduced = rendered.resize((width, cell_h), Image.Resampling.LANCZOS)
    padded_width = (width + 7) // 8 * 8
    padded = Image.new('L', (padded_width, cell_h))
    padded.paste(reduced)
    quantize = coverage_palette(bytes(palette))
    indices = bytes((quantize[value] for value in padded.tobytes()))
    packed = bytes((indices[i] << 4 | indices[i + 1] for i in range(0, len(indices), 2)))
    return (width, cell_h, packed)

def collect_translation_characters(data_cpk: Path) -> Counter:
    archive = CPK(str(data_cpk))
    count = Counter()
    temp = WORK / 'current_patch_scripts'
    temp.mkdir(exist_ok=True)
    try:
        entries = [entry for entry in archive.entries if entry['name'].upper().endswith('.DAT') and entry['name'].replace('\\', '/').split('/')[0].upper() in {'SCRIPT', 'SCRIPT_FD'} and (Path(entry['name']).name not in bws.EXCLUDE_FILES)]
        for entry in entries:
            data = archive.raw(entry)
            assert len(data) == entry['ExtractSize']
            path = temp / f"{entry['name'].replace('/', '_').replace(chr(92), '_')}"
            path.write_bytes(data)
            for line in bws.build(str(path)):
                count.update((char for char in line if 19968 <= ord(char) <= 40959))
    finally:
        archive.f.close()
    return count

def select_characters(count: Counter, msg_original, msg_patch, sys_original, sys_patch, candidate_cmaps):
    eligible = []
    for char, frequency in count.most_common():
        try:
            msg_ok = utf8key(char) in msg_original.mapping and utf8key(char) in msg_patch.mapping
            sys_ok = cp932_key(char) in sys_original.mapping and utf8key(char) in sys_patch.mapping
        except UnicodeEncodeError:
            continue
        if msg_ok and sys_ok and all((ord(char) in cmap for cmap in candidate_cmaps.values())):
            eligible.append((char, frequency))
        if len(eligible) >= SAMPLES:
            return eligible
    fallback = []
    for code in msg_original.mapping:
        if code not in msg_patch.mapping:
            continue
        try:
            char = code.to_bytes((code.bit_length() + 7) // 8 or 1, 'big').decode('utf-8')
        except UnicodeDecodeError:
            continue
        if len(char) != 1 or not 19968 <= ord(char) <= 40959:
            continue
        try:
            if cp932_key(char) not in sys_original.mapping:
                continue
        except UnicodeEncodeError:
            continue
        if utf8key(char) not in sys_patch.mapping:
            continue
        if all((ord(char) in cmap for cmap in candidate_cmaps.values())):
            fallback.append((char, count.get(char, 0)))
    already = {char for char, _ in eligible}
    fallback.sort(key=lambda x: (-x[1], ord(x[0])))
    eligible.extend(((char, freq) for char, freq in fallback if char not in already))
    assert len(eligible) >= SAMPLES, eligible
    return eligible[:SAMPLES]

def draw_panel(canvas_image: Image.Image, draw: ImageDraw.ImageDraw, y: int, title: str, rows, original, current, chars: list[str], cell_h: int, base_palette: bytes, label_font: ImageFont.FreeTypeFont, header_font: ImageFont.FreeTypeFont, x0: int, tile_w: int):
    draw.text((x0, y), title, font=header_font, fill=LABEL)
    y += 42
    label_w = 470
    for index, char in enumerate(chars):
        x = x0 + label_w + index * tile_w * SCALE
        draw.text((x + 18, y), char, font=header_font, fill=LABEL)
    y += 34
    for row_index, (label, kind) in enumerate(rows):
        top = y + row_index * (cell_h * SCALE + 26)
        draw.text((x0, top + 16), label, font=label_font, fill=LABEL)
        for index, char in enumerate(chars):
            x = x0 + label_w + index * tile_w * SCALE
            if kind == 'original_msg':
                w, h, alpha = font_crop(original, char, 'utf-8')
                tile = glyph_tile(w, h, alpha, tile_w)
            elif kind == 'current_msg':
                w, h, alpha = font_crop(current, char, 'utf-8')
                tile = glyph_tile(w, h, alpha, tile_w)
            elif kind == 'original_sys':
                w, h, alpha = font_crop(original, char, 'cp932')
                tile = glyph_tile(w, h, alpha, tile_w)
            elif kind == 'current_sys':
                w, h, alpha = font_crop(current, char, 'utf-8')
                tile = glyph_tile(w, h, alpha, tile_w)
            else:
                if kind == 'wending_half_raster':
                    face_path = FONT_PATHS['wending_regular']
                    face_size, baseline = (32, 30)
                    gwidth, gh, packed = half_pixel_stroke_glyph(face_path, char, cell_h, baseline, base_palette, face_size)
                else:
                    face_path = FONT_PATHS.get(kind, FONT_PATHS['jinshu_bold'] if kind == 'jinshu_bold_small' else FONT_PATHS[kind])
                    face_size, baseline = {'jinshu_bold_small': (29, 36)}.get(kind, {37: (31, 30), 45: (37, 36)}[cell_h])
                    face = ImageFont.truetype(str(face_path), face_size)
                    gwidth, gh, packed = glyph(face, char, cell_h, baseline, palette=base_palette)
                alpha = packed_to_alpha(gwidth, gh, packed, base_palette)
                candidate_ink = (8, 7, 8) if kind == 'wending_half_raster' else INK
                tile = glyph_tile(gwidth, gh, alpha, tile_w, ink=candidate_ink)
            canvas = Image.new('RGBA', tile.size, BG)
            canvas.alpha_composite(tile)
            canvas_image.alpha_composite(tile, (x, top))
        draw.line((x0, top + cell_h * SCALE + 4, x0 + 1515, top + cell_h * SCALE + 4), fill=RULE, width=1)

def main():
    inventory = json.loads(OVERVIEW.read_text(encoding='utf-8'))
    current_msg = read_uf((ASSETS / 'current_patch_msgfont.ffu').read_bytes())
    current_sys = read_uf((ASSETS / 'current_patch_sysfont.ffu').read_bytes())
    original_msg = read_uf((ASSETS / 'original_msgfont.ffu').read_bytes())
    original_sys = read_uf((ASSETS / 'original_sysfont.ffu').read_bytes())
    data_cpk = PATCH / 'DATA.cpk'
    counts = collect_translation_characters(data_cpk)
    cmap = {}
    for key, path in FONT_PATHS.items():
        face = ImageFont.truetype(str(path), 31)
        from fontTools.ttLib import TTFont
        with TTFont(path) as ttf:
            cmap[key] = ttf.getBestCmap()
    selected = select_characters(counts, original_msg, current_msg, original_sys, current_sys, cmap)
    chars = [char for char, _ in selected]
    frequencies = {char: frequency for char, frequency in selected}
    label_face = FONTS / 'source-han-sans' / 'SourceHanSansSC-Regular.otf'
    label_font = ImageFont.truetype(str(label_face), 20)
    header_font = ImageFont.truetype(str(label_face), 24)
    panel_w = 1600
    margin = 40
    tile_w = 56
    msg_h = 37
    sys_h = 45
    panel_header = 46
    glyph_header = 34
    msg_block = panel_header + glyph_header + len(FONT_ROWS) * (msg_h * SCALE + 26)
    sys_block = panel_header + glyph_header + len(SYS_ROWS) * (sys_h * SCALE + 26)
    image = Image.new('RGBA', (panel_w + margin * 2, margin * 2 + 116 + msg_block + 24 + sys_block), BG)
    draw = ImageDraw.Draw(image)
    draw.text((margin, margin), 'BLACK WOLVES SAGA｜原版与候选字体实字对照', font=ImageFont.truetype(str(label_face), 30), fill=LABEL)
    draw.text((margin, margin + 44), '十字取自当前补丁对白；原始两套字库按真实 FFU 解码。字格为原生高度并共同基线，预览放大 2×。', font=label_font, fill=LABEL)
    sample_text = '  '.join(chars)
    draw.text((margin, margin + 74), f'样字：{sample_text}', font=header_font, fill=LABEL)
    y_msg = margin + 116
    draw_panel(image, draw, y_msg, '对话字库 msgfont｜原生字格 37 px；候选字号 32 px，共同基线 30 px', FONT_ROWS, original_msg, current_msg, chars, msg_h, original_msg.prefix, label_font, header_font, margin, tile_w)
    y_sys = y_msg + msg_block + 24
    draw_panel(image, draw, y_sys, '系统字库 sysfont｜原生字格 45 px；候选字号 29 px，共同基线 36 px', SYS_ROWS, original_sys, current_sys, chars, sys_h, b'', label_font, header_font, margin, tile_w)
    image.convert('RGB').save(OUT, quality=95)
    audit = {'source_xci': inventory['source_xci'], 'source_xci_sha256': inventory['source_xci_sha256'], 'current_patch_zip': inventory['current_patch_zip'], 'current_patch_zip_sha256': inventory['current_patch_zip_sha256'], 'sample_glyphs': [{'char': c, 'frequency_in_current_patch_story': frequencies[c]} for c in chars], 'candidate_fonts': {key: {'path': str(path), 'sha256': __import__('hashlib').sha256(path.read_bytes()).hexdigest(), 'licensed_under': str(path.parent / license_name) if (path.parent / license_name).exists() else 'see shared font package documentation'} for key, (path, license_name) in {'wending_regular': (FONT_PATHS['wending_regular'], 'ARPHICPL.TXT'), 'jinshu_regular': (FONT_PATHS['jinshu_regular'], 'LICENSE.txt'), 'jinshu_medium': (FONT_PATHS['jinshu_medium'], 'LICENSE.txt'), 'jinshu_bold': (FONT_PATHS['jinshu_bold'], 'LICENSE.txt')}.items()}, 'preview': str(OUT), 'preview_claim': 'static CPU render from original/current FFU glyph records and candidate TTF/OTF; 2x inspection scale; not an in-game screenshot'}
    audit['preview'] = str(OUT)
    audit['preview_claim'] = 'static CPU render from original/current FFU glyph records and candidate font rasterized into the native FFU palette; message sample is rerasterized at 2x with a 1px high-resolution stroke (0.5px at game scale), slightly enlarged, and drawn in deeper ink; system sample uses CC Bold at 29px; 2x inspection scale; not an in-game screenshot'
    audit['revision_parameters'] = {'msgfont': {'font': '文鼎PL简报宋 Regular', 'font_size_px': 32, 'cell_height_px': 37, 'baseline_px': 30, 'embolden_px': 0.5, 'method': '2x FreeType rasterization with 1px high-resolution stroke, Lanczos reduction, then original FFU palette quantization', 'ink_rgb': [8, 7, 8]}, 'sysfont': {'font': '寒蝉锦书宋 CC Bold', 'font_size_px': 29, 'cell_height_px': 45, 'baseline_px': 36}}
    AUDIT_OUT.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(audit, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
