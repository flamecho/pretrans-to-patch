raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2fa65da9ae as _ptp_config
from pathlib import Path
import json, sys
import UnityPy
from PIL import Image, ImageDraw, ImageFont
w = Path(_ptp_config.value('input_6513a67466'))
s = UnityPy.load(str(w / 'original/Data/StreamingAssets/scene/scene'))
f = next((o for o in s.objects if o.type.name == 'MonoBehaviour' and 'm_CharacterTable' in o.read_typetree()))
t = f.read_typetree()
e = UnityPy.load(str(w / 'original/Data/data.unity3d'))
for o in e.objects:
    if o.type.name == 'MonoBehaviour' and o.assets_file.name == 'resources.assets' and (o.path_id == 932):
        x = o.read_typetree(nodes=f.serialized_type.nodes, check_read=False)
        (w / 'reports/original_tmp_font.json').write_text(json.dumps(x, ensure_ascii=False, indent=2), encoding='utf-8')
        print('TMP DATA', o.assets_file.name, o.path_id, x['m_Name'], x['m_FaceInfo'], x['material'], x['m_AtlasTextures'])
        texref = x['m_AtlasTextures'][0]['m_PathID']
        tex = next((a for a in e.objects if a.assets_file.name == o.assets_file.name and a.path_id == texref))
        tx = tex.read()
        print('TEXTURE', tx.m_Width, tx.m_Height, tx.m_TextureFormat, tx.m_StreamData, tx.m_PlatformBlob)
        tx.image.save(w / 'preview/original_atlas.png')
        mat = next((a for a in e.objects if a.assets_file.name == o.assets_file.name and a.path_id == x['material']['m_PathID']))
        mt = mat.read_typetree()
        (w / 'reports/original_tmp_material.json').write_text(json.dumps(mt, ensure_ascii=False, indent=2), encoding='utf-8')
        print('MATERIAL', mt)
        break
font = next((w / 'preview/fonts').glob('original_Data_data.unity3d_*.ttf'))
candidates = [('Original FOT Skip M', font), ('Source Han Sans Regular', Path(_ptp_config.value('input_3a8d4edae8'))), ('Source Han Sans Medium', Path(_ptp_config.value('input_54b3d8619d'))), ('LXGW XiHei', Path(_ptp_config.value('input_51ffaf3b1b')))]
im = Image.new('RGB', (1100, 520), 'white')
d = ImageDraw.Draw(im)
for i, (name, p) in enumerate(candidates):
    d.text((10, i * 130 + 5), name, fill='black')
    d.text((15, i * 130 + 40), '春夏秋冬花月星空物語、。？！……——', font=ImageFont.truetype(str(p), 40), fill='black')
im.save(w / 'preview/inspection_original_candidates.png')
