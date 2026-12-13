"""Render authenticated texture-group contact sheets for manual UI/CG triage."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_f19fb60a64 as _ptp_config
import json
from collections import defaultdict
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from patch_codecs import members, unpack
from project_io import WORK, save_json, sha
from ui_texture_codec import decode, texture_records
ROOT = WORK / 'analysis/ui_texture_candidates'
SHEETS = ROOT / 'sheets'
ALLOWED_GROUPS = {'title', 'chapter', 'storylist_sel', 'chara_select', 'chara_info', 'summary_title', 'summary_title_addon', 'summary_addon', 'extra', 'rights', 'other'}

def main():
    SHEETS.mkdir(exist_ok=True)
    index = []
    grouped = defaultdict(list)
    rows = json.loads((ROOT / 'inventory.json').read_text(encoding='utf-8'))
    for row in rows:
        path = ROOT / Path(row['path']).name
        archive = path.read_bytes()
        assert sha(archive) == row['sha256']
        for entry in members(archive):
            data = unpack(archive, entry)
            for texture in texture_records(data):
                name = texture['name']
                group = row['group']
                if group not in ALLOWED_GROUPS:
                    continue
                image = decode(data, texture)
                key = f't{len(index):04}'
                index.append({'id': key, 'archive': row['name'], 'archive_sha256': row['sha256'], 'group': group, 'member': entry[0], 'texture': name, 'dimensions': [image.width, image.height], 'image_sha256': sha(image.tobytes())})
                grouped[group].append((key, image))
    label = ImageFont.truetype(_ptp_config.value('input_83fc49ad20'), 15)
    per_page = 24
    for group, values in grouped.items():
        for page in range((len(values) + per_page - 1) // per_page):
            subset = values[page * per_page:(page + 1) * per_page]
            sheet = Image.new('RGB', (1600, 48 + (len(subset) + 3) // 4 * 185), '#e7e3dd')
            draw = ImageDraw.Draw(sheet)
            draw.text((10, 8), f'texture~{group} | page {page + 1}/{(len(values) + per_page - 1) // per_page}', font=label, fill='#201d24')
            for position, (key, image) in enumerate(subset):
                x, y = (position % 4 * 400, 40 + position // 4 * 185)
                draw.rectangle((x + 4, y + 4, x + 396, y + 153), fill='#433b46')
                small = image.copy()
                small.thumbnail((384, 144))
                sheet.paste(small, (x + (400 - small.width) // 2, y + 4 + (148 - small.height) // 2), small if 'A' in small.getbands() else None)
                row = next((r for r in index if r['id'] == key))
                draw.text((x + 7, y + 157), f"{key} {row['texture']} {image.width}x{image.height}", font=label, fill='#201d24')
            sheet.save(SHEETS / f'{group}_{page + 1:02}.png')
    save_json(ROOT / 'texture_candidates.json', index)
    print(json.dumps({'images': len(index), 'groups': {key: len(values) for key, values in grouped.items()}, 'contact_sheets': len(list(SHEETS.glob('*.png')))}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
