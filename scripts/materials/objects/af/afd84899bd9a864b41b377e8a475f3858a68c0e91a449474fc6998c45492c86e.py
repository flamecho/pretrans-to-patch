"""Decode native UI textures for human review; leave all source archives unchanged."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_f19fb60a64 as _ptp_config
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from patch_codecs import members, sarc, unpack
from project_io import REPORT, WORK, progress, save_json, sha
from ui_texture_codec import decode, texture_records
OUT = WORK / 'analysis/ui_images'

def main():
    (OUT / 'png').mkdir(parents=True, exist_ok=True)
    (OUT / 'sheets').mkdir(exist_ok=True)
    rows = []
    label = ImageFont.truetype(_ptp_config.value('input_0a14ac3fc2'), 14)
    for path in sorted((WORK / 'original/effective/romfs/Archive').glob('*.bea')):
        if any((part in path.name for part in ('.enUS.', 'script', 'font', 'static~', 'efx_'))):
            continue
        archive = path.read_bytes()
        images = []
        for entry in members(archive):
            raw = unpack(archive, entry)
            children = sarc(raw) if raw[:4] == b'SARC' else [(entry[0], raw)]
            for nested, data in children:
                if data[:4] != b'BNTX':
                    continue
                for texture in texture_records(data):
                    identifier = f'u{len(rows):04}'
                    image = decode(data, texture)
                    target = OUT / 'png' / (identifier + '.png')
                    image.save(target)
                    row = {'id': identifier, 'archive': path.name, 'archive_sha256': sha(archive), 'member': entry[0], 'nested': nested, 'bntx_sha256': sha(data), 'texture': texture, 'png': str(target), 'png_sha256': sha(target.read_bytes())}
                    rows.append(row)
                    images.append((row, image))
        if not images:
            continue
        for page in range((len(images) + 19) // 20):
            subset = images[page * 20:(page + 1) * 20]
            sheet = Image.new('RGB', (1600, 190 * ((len(subset) + 3) // 4) + 40), '#e4dfd7')
            draw = ImageDraw.Draw(sheet)
            draw.text((10, 8), path.name + f'  page {page + 1}', font=label, fill='#201d24')
            for index, (row, image) in enumerate(subset):
                x, y = (index % 4 * 400, 40 + index // 4 * 190)
                draw.rectangle((x + 4, y + 3, x + 395, y + 157), fill='#48404b')
                small = image.copy()
                small.thumbnail((386, 150))
                sheet.paste(small, (x + (400 - small.width) // 2, y + (160 - small.height) // 2), small)
                text = f"{row['id']} {row['texture']['name']} {image.width}x{image.height}"
                draw.text((x + 8, y + 162), text, font=label, fill='#201d24')
            sheet.save(OUT / 'sheets' / (path.name.replace('.bea', '') + f'_{page + 1}.png'))
    save_json(OUT / 'inventory.json', rows)
    progress(f'图片盘点：已从原生界面包解码{len(rows)}个纹理并生成联系表；开始逐项区分文字、装饰、人物/CG缩略图与另一分册内容，尚未修改图像。')
    print(json.dumps({'textures': len(rows), 'archives': len({row['archive'] for row in rows}), 'contact_sheets': len(list((OUT / 'sheets').glob('*.png')))}, ensure_ascii=False))
if __name__ == '__main__':
    main()
