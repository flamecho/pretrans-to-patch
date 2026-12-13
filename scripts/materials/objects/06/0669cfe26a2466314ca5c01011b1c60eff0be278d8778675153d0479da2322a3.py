raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
from continue_native_v011 import *
from PIL import Image, ImageDraw, ImageFont
from UnityPy.export.SpriteHelper import SpriteSettings
OUT = BUILD11 / 'ui_sprites_v013'

def main():
    OUT.mkdir(exist_ok=True)
    members = [f'Data/sharedassets{i}.assets' for i in range(2, 18)]
    for bundle in ('5e7d8f74d366476d0446a5ff12899e01', '8075dace83a1ffca189e957992715cc3', '82ad5a516ba14cb9167c991517d64987', 'bbe40ab1b44678e5524b6c0f27ceb4ca'):
        members.append(f'Data/StreamingAssets/aa/Switch/{bundle}.bundle')
    missing_streams = [f'Data/sharedassets{i}.assets.resS' for i in range(2, 18) if not (SOURCE / f'Data/sharedassets{i}.assets.resS').exists()]
    if missing_streams:
        mounted = mounted_source()
        _, _, view, files, _ = mounted['update']
        for member in missing_streams:
            if member in files:
                stage_source(member, view, files)
    records = []
    errors = []
    for member in members:
        path = SOURCE / member
        if not path.exists():
            continue
        env = UnityPy.load(str(path))
        for obj in env.objects:
            if obj.type.name != 'Sprite':
                continue
            sprite = obj.read()
            name = sprite.m_Name
            if not re.search('(?i)(txt|text|title|name|guide|menu|button|btn|ch_\\d|item|chapter|interlude|prologue|word|skip|save|load|tab|logo|caution)', name):
                continue
            try:
                atlas = sprite.m_SpriteAtlas.deref_parse_as_object() if sprite.m_SpriteAtlas else None
                if atlas is None and sprite.m_AtlasTags:
                    atlas = next((x.read() for x in env.objects if x.type.name == 'SpriteAtlas' and x.peek_name() == sprite.m_AtlasTags[0]), None)
                rd = next((v for k, v in atlas.m_RenderDataMap if k == sprite.m_RenderDataKey)) if atlas else sprite.m_RD
                rect = rd.textureRect
                settings = SpriteSettings(rd.settingsRaw)
                tex = rd.texture.deref()
                texdata = tex.read()
                img = sprite.image
                file = OUT / f'{len(records):04}_{name}.png'
                img.save(file)
                records.append({'index': len(records), 'member': member, 'path_id': obj.path_id, 'name': name, 'texture_id': tex.path_id, 'texture_asset': tex.assets_file.name, 'texture_name': texdata.m_Name, 'rect': {'x': rect.x, 'y': rect.y, 'width': rect.width, 'height': rect.height}, 'settings': rd.settingsRaw, 'rotation': int(settings.packingRotation), 'packing_mode': int(settings.packingMode), 'preview': str(file), 'size': list(img.size)})
            except Exception as exc:
                errors.append({'member': member, 'name': name, 'error': str(exc)})
                if len(errors) < 4:
                    print(errors[-1], flush=True)
        print('Exported', member, len(records), len(errors), flush=True)
    save_json(BUILD11 / 'ui_sprite_carriers_v013.json', records)
    save_json(BUILD11 / 'ui_sprite_export_errors_v013.json', errors)
    font = ImageFont.truetype(_ptp_config.value('input_d52c7c2547'), 14)
    for start in range(0, len(records), 48):
        sheet = Image.new('RGB', (1400, 12 * 125), (43, 46, 53))
        d = ImageDraw.Draw(sheet)
        for j, r in enumerate(records[start:start + 48]):
            x = j % 4 * 350
            y = j // 4 * 125
            im = Image.open(r['preview']).convert('RGBA')
            im.thumbnail((338, 95))
            sheet.paste(im, (x + 6, y + 24), im)
            d.text((x + 6, y + 3), f"{r['index']} {r['name']}", font=font, fill='white')
        sheet.save(OUT / f'sheet_{start:04}.png')
if __name__ == '__main__':
    main()
