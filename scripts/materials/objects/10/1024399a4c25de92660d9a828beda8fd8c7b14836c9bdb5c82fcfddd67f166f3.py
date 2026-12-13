raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
from pathlib import Path
import json, struct
from PIL import Image, ImageDraw, ImageFont
root = Path(_ptp_config.value('input_d927cad70c'))
shared = Path(_ptp_config.value('input_7a022aa456'))
characters = '人心山水木金日月空花'
profiles = [{'id': 'dialogue', 'map': 'KERNING.BIN', 'atlas': 'FONT.DDS', 'candidate': 'SourceHanSerifSC-Regular.otf', 'family': 'Source Han Serif SC', 'style': 0, 'cell': 72, 'em': 52, 'stroke': 4.8, 'rgb': '291418', 'label': '正文 / 普通对白', 'proposal': '思源宋体 SC Regular 400；原生深色描边 4.8 px'}, {'id': 'entry', 'map': 'KERNING_ENTRY.BIN', 'atlas': 'FONT_ENTRY.DDS', 'candidate': 'SourceHanSerifSC-SemiBold.otf', 'family': 'Source Han Serif SC SemiBold', 'style': 0, 'cell': 88, 'em': 64, 'stroke': 5.8, 'rgb': '8B3031', 'label': '履历 / 较大字号', 'proposal': '思源宋体 SC SemiBold 600；原生红色描边 5.8 px'}, {'id': 'name', 'map': 'KERNING_NAME.BIN', 'atlas': 'FONT_NAME.DDS', 'candidate': 'SourceHanSerifSC-Heavy.otf', 'family': 'Source Han Serif SC Heavy', 'style': 0, 'cell': 88, 'em': 64, 'stroke': 0.0, 'rgb': '000000', 'label': '普通名札', 'proposal': '思源宋体 SC Heavy 900；保留白色遮罩，不加描边'}, {'id': 'name_white', 'map': 'KERNING_NAME_W.BIN', 'atlas': 'FONT_NAME_W.DDS', 'candidate': 'SourceHanSerifSC-Heavy.otf', 'family': 'Source Han Serif SC Heavy', 'style': 0, 'cell': 88, 'em': 64, 'stroke': 0.0, 'rgb': '000000', 'label': '白色名札', 'proposal': '思源宋体 SC Heavy 900；保留白色遮罩，不加描边'}]

def utf8_key(ch):
    return int.from_bytes(ch.encode('utf-8').ljust(3, b'\x00'), 'big')
for p in profiles:
    data = (root / f"original_{p['map']}").read_bytes()
    n = struct.unpack_from('<I', data)[0]
    rows = {}
    for i in range(n):
        row = data[4 + i * 28:4 + (i + 1) * 28]
        key = struct.unpack_from('<I', row)[0]
        for c in characters:
            if key == utf8_key(c):
                rows[c] = row
                break
    missing = set(characters) - set(rows)
    if missing:
        raise RuntimeError(f"{p['map']} lacks {missing}")
    p['rows'] = rows
    manifest = root / f"preview_{p['id']}.tsv"
    manifest.write_text(''.join((f"{ord(c):X}\t{p['cell']}\t{p['em']}\t{p['stroke']:.2f}\t{p['rgb']}\t{p['style']}\n" for c in characters)), encoding='utf-8')
lines = ["$ErrorActionPreference = 'Stop'", f"$source = Get-Content -LiteralPath '{root / 'DigitFontPreview.cs'}' -Raw -Encoding UTF8", 'Add-Type -TypeDefinition $source -ReferencedAssemblies System.Drawing']
for p in profiles:
    lines.append(f"[DigitFontNative]::RenderPreviewTiles('{shared / p['candidate']}', '{p['family']}', '{root / ('preview_' + p['id'] + '.tsv')}', '{root / ('candidate_' + p['id'] + '.bgra')}')")
(root / 'render_previews.ps1').write_text('\n'.join(lines) + '\n', encoding='utf-8')
ms_font = ImageFont.truetype(_ptp_config.value('input_6ad892efc5'), 30)
small_font = ImageFont.truetype(_ptp_config.value('input_6ad892efc5'), 22)
all_rows = []
for p in profiles:
    atlas = Image.open(root / f"original_{p['atlas']}").convert('RGBA')
    raw = (root / f"candidate_{p['id']}.bgra").read_bytes()
    cell = p['cell']
    tile_bytes = cell * cell * 4
    if len(raw) != 10 * tile_bytes:
        raise RuntimeError(f"bad render length for {p['id']}: {len(raw)}")
    sample_rows = []
    for idx, c in enumerate(characters):
        row = p['rows'][c]
        x0, y0, x1, y1 = struct.unpack_from('<4f', row, 12)
        rect = tuple((round(v * 8192) for v in (x0, y0, x1, y1)))
        source = atlas.crop(rect)
        if source.size != (cell, cell):
            raise RuntimeError(f"unexpected source crop {p['id']} {c}: {source.size}")
        tile = Image.frombytes('RGBA', (cell, cell), bytes(sum(([raw[j + 2], raw[j + 1], raw[j], raw[j + 3]] for j in range(idx * tile_bytes, (idx + 1) * tile_bytes, 4)), [])))
        sample_rows.append((source.resize((cell * 2, cell * 2), Image.Resampling.NEAREST), tile.resize((cell * 2, cell * 2), Image.Resampling.NEAREST)))
    all_rows.append((p, sample_rows))
col_w = 190
header_h = 78
label_h = 38
row_h = 180
height = 92 + sum((header_h + label_h + 2 * row_h + 28 for _ in profiles))
canvas = Image.new('RGB', (col_w * 10 + 60, height), (43, 43, 43))
draw = ImageDraw.Draw(canvas)
draw.text((30, 18), '数乱digit 原生字库字形 / 中文候选十字对比', font=ms_font, fill=(248, 248, 248))
draw.text((30, 57), '10 个相同字：原版来自当前 XCI 字库 UV；候选按原资源格、字号和描边参数渲染（CPU 预览，非游戏实机截图）。', font=small_font, fill=(212, 212, 212))
y = 104
for p, sample_rows in all_rows:
    draw.text((30, y), f"{p['label']}  |  原资源：{p['map']} / {p['atlas']}", font=ms_font, fill=(255, 228, 170))
    y += header_h
    draw.text((30, y), '原版游戏实际字形（原生字库裁取）', font=small_font, fill=(225, 225, 225))
    y += label_h
    for i, (source, candidate) in enumerate(sample_rows):
        x = 30 + i * col_w
        canvas.paste((34, 34, 34), (x, y, x + col_w - 12, y + row_h))
        draw.text((x + col_w // 2 - 12, y + 4), characters[i], font=small_font, fill=(170, 170, 170))
        canvas.paste(source, (x + (col_w - source.width) // 2, y + 34), source)
    y += row_h
    draw.text((30, y), f"拟用替代：{p['proposal']}", font=small_font, fill=(205, 232, 255))
    y += label_h
    for i, (source, candidate) in enumerate(sample_rows):
        x = 30 + i * col_w
        canvas.paste((34, 34, 34), (x, y, x + col_w - 12, y + row_h))
        draw.text((x + col_w // 2 - 12, y + 4), characters[i], font=small_font, fill=(170, 170, 170))
        canvas.paste(candidate, (x + (col_w - candidate.width) // 2, y + 34), candidate)
    y += row_h + 28
canvas.save(root / 'font-preview-contact-20261206.png')
for p, sample_rows in all_rows:
    single = Image.new('RGB', (col_w * 10 + 60, header_h + label_h + 2 * row_h + label_h + row_h + 60), (43, 43, 43))
    d = ImageDraw.Draw(single)
    sy = 12
    d.text((30, sy), f"{p['label']} 原字库与替代候选", font=ms_font, fill=(255, 228, 170))
    sy += header_h
    d.text((30, sy), '原版游戏实际字形', font=small_font, fill='white')
    sy += label_h
    for i, (source, candidate) in enumerate(sample_rows):
        x = 30 + i * col_w
        d.text((x + col_w // 2 - 12, sy), characters[i], font=small_font, fill=(170, 170, 170))
        single.paste(source, (x + (col_w - source.width) // 2, sy + 32), source)
    sy += row_h
    d.text((30, sy), p['proposal'], font=small_font, fill=(205, 232, 255))
    sy += label_h
    for i, (source, candidate) in enumerate(sample_rows):
        x = 30 + i * col_w
        d.text((x + col_w // 2 - 12, sy), characters[i], font=small_font, fill=(170, 170, 170))
        single.paste(candidate, (x + (col_w - candidate.width) // 2, sy + 32), candidate)
    single.save(root / f"font-preview-{p['id']}-20261206.png")
print(json.dumps({'profiles': [{'id': p['id'], 'label': p['label'], 'font': p['candidate'], 'family': p['family'], 'weight': p['proposal'], 'sample': characters, 'cell_pixels': p['cell']} for p, _ in all_rows], 'contact_sheet': str(root / 'font-preview-contact-20261206.png')}, ensure_ascii=False, indent=2))
