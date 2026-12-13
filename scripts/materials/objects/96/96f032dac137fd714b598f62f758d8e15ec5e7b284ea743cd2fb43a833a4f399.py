"""Inspect native scene consumers and image candidates once, checkpoint results."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
from project_context import *
import collections
from PIL import Image, ImageDraw, ImageFont

def walk_strings(value, prefix=''):
    if isinstance(value, dict):
        for k, v in value.items():
            yield from walk_strings(v, f'{prefix}.{k}' if prefix else k)
    elif isinstance(value, list):
        for i, v in enumerate(value):
            yield from walk_strings(v, f'{prefix}[{i}]')
    elif isinstance(value, str) and value:
        yield (prefix, value)

def main():
    import UnityPy
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    PREVIEWS.mkdir(parents=True, exist_ok=True)
    fontenv = UnityPy.load(str(next((SOURCE / 'Data/StreamingAssets/aa/Switch').glob('prefab_assets_all_*.bundle'))))
    font_templates = {o.serialized_type.script_id: o.serialized_type.node for o in fontenv.objects if o.type.name == 'MonoBehaviour' and 'm_CharacterTable' in o.read_typetree()}
    mounted = mounted_source()
    _, _, view, files, meta = mounted['update']
    results, font_copies, images = ([], [], [])
    targets = [n for n in files if n.startswith('Data/level') or n.endswith('.assets')]
    for member in sorted(targets):
        raw = stage_source(member, view, files)
        env = UnityPy.load(raw)
        objects = {o.path_id: o for o in env.objects}
        names = {}
        rects = {}
        for o in env.objects:
            if o.type.name == 'GameObject':
                names[o.path_id] = o.peek_name()
            elif o.type.name == 'RectTransform':
                rt = o.read_typetree()
                rects[rt.get('m_GameObject', {}).get('m_PathID')] = (o, rt)
        for o in env.objects:
            typ = o.type.name
            if typ in ('Sprite', 'Texture2D'):
                images.append({'member': member, 'path_id': o.path_id, 'type': typ, 'name': o.peek_name()})
            if typ != 'MonoBehaviour':
                continue
            try:
                node = font_templates.get(o.serialized_type.script_id)
                tree = o.read_typetree(nodes=node) if node else o.read_typetree()
            except Exception:
                continue
            if 'm_CharacterTable' in tree:
                font_copies.append({'member': member, 'path_id': o.path_id, 'name': tree.get('m_Name'), 'script_id': o.serialized_type.script_id.hex(), 'tree': tree})
            if 'm_fontAsset' in tree or 'm_FontData' in tree or 'm_text' in tree or ('m_Text' in tree):
                game_id = tree.get('m_GameObject', {}).get('m_PathID')
                parent, rect = rects.get(game_id, (None, None))
                ancestry = []
                for _ in range(12):
                    if not rect:
                        break
                    go = rect.get('m_GameObject', {}).get('m_PathID')
                    ancestry.append(names.get(go, str(go)))
                    par = rect.get('m_Father', {}).get('m_PathID')
                    rect = objects[par].read_typetree() if par in objects else None
                results.append({'member': member, 'path_id': o.path_id, 'name': names.get(game_id), 'ancestry': ancestry, 'tree': tree, 'rect': parent.read_typetree() if parent else None})
        progress(f'Scene inventory: {member}, text/font consumers {len(results)}, font copies {len(font_copies)}')
    save_json(EVIDENCE / 'text_consumers.json', results)
    save_json(EVIDENCE / 'native_font_copies.json', font_copies)
    save_json(EVIDENCE / 'builtin_image_inventory.json', images)
    chosen = ['Data/sharedassets1.assets', 'Data/sharedassets4.assets', 'Data/sharedassets6.assets', 'Data/sharedassets7.assets', 'Data/sharedassets8.assets', 'Data/sharedassets16.assets', 'Data/StreamingAssets/aa/Switch/5e7d8f74d366476d0446a5ff12899e01.bundle', 'Data/StreamingAssets/aa/Switch/8075dace83a1ffca189e957992715cc3.bundle', 'Data/StreamingAssets/aa/Switch/82ad5a516ba14cb9167c991517d64987.bundle']
    thumbs = []
    for member in chosen:
        stage_source(member, view, files)
        if not member.endswith('.bundle'):
            stream = member + '.resS'
            if stream in files:
                stage_source(stream, view, files)
        env = UnityPy.load(str(SOURCE / member))
        for o in env.objects:
            if o.type.name != 'Texture2D':
                continue
            try:
                im = o.read().image.convert('RGBA')
            except Exception as exc:
                progress(f'Texture decode pending: {member}:{o.path_id} {exc}')
                continue
            filename = f'{Path(member).stem}_{o.path_id}.png'
            p = PREVIEWS / 'source_textures' / filename
            p.parent.mkdir(exist_ok=True)
            im.save(p)
            thumbs.append({'member': member, 'path_id': o.path_id, 'name': o.peek_name(), 'dimensions': list(im.size), 'preview': str(p)})
    label = ImageFont.truetype(_ptp_config.value('input_0cf6fcaf22'), 15)
    for start in range(0, len(thumbs), 12):
        sheet = Image.new('RGB', (1440, 4 * 270), (48, 51, 59))
        draw = ImageDraw.Draw(sheet)
        for j, row in enumerate(thumbs[start:start + 12]):
            im = Image.open(row['preview']).convert('RGBA')
            im.thumbnail((460, 226))
            x, y = (j % 3 * 480, j // 3 * 270)
            sheet.paste(im, (x + 10, y + 35), im)
            draw.text((x + 8, y + 3), f"{start + j}: {row['name']} {row['dimensions']}", font=label, fill='white')
        sheet.save(PREVIEWS / f'texture_sheet_{start:03}.png')
    save_json(EVIDENCE / 'texture_previews.json', thumbs)
    for pr, *_ in mounted.values():
        pr.f.close()
    progress(f'Native consumer inventory complete: {len(results)} components; {len(font_copies)} font copies; {len(thumbs)} texture previews')
if __name__ == '__main__':
    main()
