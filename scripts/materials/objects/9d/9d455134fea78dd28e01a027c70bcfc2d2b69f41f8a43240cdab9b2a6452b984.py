"""Read-only decoder for the four remaining actual GIM format variants."""
import _ptp_source_config_461353dc2a as _ptp_config
import struct
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from revision_support import WORK, save, progress

def decode(path):
    data = path.read_bytes()
    at = 16
    image_at = None
    while at < len(data):
        kind, reserved, size, next_at, payload_at = struct.unpack_from('<HHIII', data, at)
        assert reserved == 0 and size >= 16 and (at + size <= len(data))
        if kind == 4:
            image_at = at + payload_at
            image_end = at + size
        at += next_at
    assert at == len(data) and image_at is not None
    fmt, order, w, h, bpp, align, halign = struct.unpack_from('<7H', data, image_at + 4)
    start = image_at + struct.unpack_from('<I', data, image_at + 28)[0]
    if fmt == 10:
        assert order == 0 and w % 4 == 0 and (h % 4 == 0)
        packed = np.frombuffer(data[start:image_end], np.uint8).reshape(-1, 16)
        assert len(packed) == w * h // 16
        pc = packed[:, [14, 15, 8, 9, 10, 11, 12, 13, 4, 5, 6, 7, 0, 1, 2, 3]]
        image = Image.frombytes('RGBA', (w, h), pc.tobytes(), 'bcn', (3,))
    else:
        assert fmt == 1 and bpp == 16 and (order in (0, 1))
        stride = (w * 2 + align - 1) // align * align
        rows = (h + halign - 1) // halign * halign
        packed = np.frombuffer(data[start:image_end], np.uint8)
        assert len(packed) == stride * rows
        if order:
            linear = packed.reshape(rows // 8, stride // 16, 8, 16).transpose(0, 2, 1, 3).reshape(rows, stride)
        else:
            linear = packed.reshape(rows, stride)
        values = np.frombuffer(linear.copy().tobytes(), '<u2').reshape(rows, stride // 2)[:h, :w].astype(np.uint32)
        rgba = np.stack([(values & 31) * 255 // 31, (values >> 5 & 31) * 255 // 31, (values >> 10 & 31) * 255 // 31, (values >> 15) * 255], axis=-1).astype(np.uint8)
        image = Image.fromarray(rgba)
    return (image, fmt)

def main():
    import json
    paths = [Path(p) for p in json.loads((WORK / 'image_additional_formats.json').read_text('utf-8'))]
    sheet = Image.new('RGB', (1440, 1000), '#59646c')
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype(_ptp_config.value('input_0b9cf811fa'), 20)
    rows = []
    for i, path in enumerate(paths):
        image, fmt = decode(path)
        relative = path.relative_to(WORK / 'original_images')
        target = WORK / 'decoded_images' / relative.with_suffix('.png')
        target.parent.mkdir(parents=True, exist_ok=True)
        image.save(target)
        x, y = (i % 2 * 720, i // 2 * 480)
        draw.text((x + 10, y + 10), f'{relative.name} format={fmt}', font=font, fill='white')
        sheet.paste(image, (x + 10, y + 50), image)
        rows.append({'source': str(relative), 'format': fmt, 'png': str(target), 'readonly': True})
    sheet.save(WORK / 'ui_detail_sheets/remaining_formats.png')
    save(WORK / 'other_gim_decode.json', {'images': rows, 'psp_dxt5_field_order_reference': 'https://github.com/hrydgard/ppsspp/blob/master/GPU/Common/TextureDecoder.h', 'dxt_decoder': 'Pillow bcn independent standard BC3 after field permutation', 'game_launched': False})
    progress('已补完另外4张GIM的只读解码：3张PSP块压缩纹理与1张直接色图，准备目视确认是否存在需翻译文字。')
if __name__ == '__main__':
    main()
