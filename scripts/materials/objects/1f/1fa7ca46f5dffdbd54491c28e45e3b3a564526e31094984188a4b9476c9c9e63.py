import _ptp_source_config_461353dc2a as _ptp_config
from pathlib import Path
import math
from PIL import Image, ImageDraw, ImageFont
from revision_support import WORK, save, progress
from gim_native import GIM

def main():
    decoded = WORK / 'decoded_images'
    decoded.mkdir(exist_ok=True)
    rows = []
    unsupported = []
    for path in sorted((WORK / 'original_images').rglob('*.gim')):
        import struct
        if struct.unpack_from('<H', path.read_bytes(), 68)[0] not in (4, 5):
            unsupported.append(str(path))
            continue
        g = GIM(path)
        assert g.encode_indices(g.indices) == g.data
        relative = path.relative_to(WORK / 'original_images')
        target = decoded / relative.with_suffix('.png')
        target.parent.mkdir(parents=True, exist_ok=True)
        g.image.save(target)
        rows.append({'source': str(relative), 'png': str(target), 'width': g.width, 'height': g.height, 'palette_format': g.palette_format, 'roundtrip_byte_exact': True})
    sheets = WORK / 'image_contact_sheets'
    sheets.mkdir(exist_ok=True)
    font = ImageFont.truetype(_ptp_config.value('input_71fafc5e30'), 15)
    for group in ['names', 'ui']:
        chosen = [r for r in rows if r['source'].startswith('subimage') == (group == 'names')]
        page_count = math.ceil(len(chosen) / 48)
        for page in range(page_count):
            sheet = Image.new('RGB', (1440, 8 * 174), '#59646c')
            draw = ImageDraw.Draw(sheet)
            for i, row in enumerate(chosen[page * 48:(page + 1) * 48]):
                x, y = (i % 6 * 240, i // 6 * 174)
                image = Image.open(row['png']).convert('RGBA')
                image.thumbnail((234, 140))
                sheet.paste(image, (x + (240 - image.width) // 2, y + 2), image)
                label = str(Path(row['source']).name)
                draw.text((x + 2, y + 142), label, font=font, fill='white')
                draw.text((x + 2, y + 158), f"{page * 48 + i:03d}  {row['width']}×{row['height']}", font=font, fill='#dae9ed')
            sheet.save(sheets / f'{group}_{page + 1:02d}.jpg', quality=95)
    save(WORK / 'image_readback_inventory.json', rows)
    save(WORK / 'image_additional_formats.json', unsupported)
    progress(f'已提取94张图片名札与431张非CG图片，{len(rows)}张索引GIM通过调色板/swizzle原字节往返检查；另{len(unsupported)}张为直接色/块压缩格式待单独解码。已生成联系表，正在逐图登记需要重绘的文字。')
if __name__ == '__main__':
    main()
