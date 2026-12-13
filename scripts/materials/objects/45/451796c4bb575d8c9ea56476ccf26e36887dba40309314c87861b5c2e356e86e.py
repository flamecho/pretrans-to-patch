"""Recover the pre-outline masks and trace the native Alpha8 materials."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
from dual_common import *
import zipfile
from PIL import Image
import UnityPy
ROOT = W / 'alpha8'
ROOT.mkdir(exist_ok=True)
log(_ptp_config.value('text_data_12937aa444'))
inputs = {'main_original': Path(_ptp_config.value('input_9977650248')), 'fan_original': W / 'fan_original/original/archive.psarc', 'main_current': runtime_dir('main_v022') / 'archive.psarc', 'fan_current': runtime_dir('fan_v020') / 'archive.psarc'}
oldzip = RELEASES / 'TOKYO_YAMANOTE_BOYS_MAIN_PSV_v0.1.1_原生资源换行修复候选_20261205.zip'
with zipfile.ZipFile(oldzip) as z:
    source = z.read('app/PCSG01048/archive.psarc')
    target = ROOT / 'preoutline.psarc'
    if target.exists():
        assert sha(target) == sha(source)
    else:
        target.write_bytes(source)
inputs['preoutline'] = target
results = {}
for key, path in inputs.items():
    archive = Psarc(path)
    out = ROOT / key / 'Media'
    out.mkdir(parents=True, exist_ok=True)
    for name in ['resources.assets', 'resources.assets.resS']:
        data = archive.read('Media/' + name)
        target = out / name
        if target.exists():
            assert sha(target) == sha(data)
        else:
            target.write_bytes(data)
    env = UnityPy.load(str(out / 'resources.assets'))
    objects = {o.path_id: o for o in env.objects}
    fontid = 5670 if key.startswith('fan') else 4384
    font = objects[fontid].read_typetree()
    texture = objects[font['m_Texture']['m_PathID']].read_typetree()
    materialid = font['m_DefaultMaterial']['m_PathID']
    material = objects[materialid].read_typetree()
    shaderid = material['m_Shader']['m_PathID']
    shader_obj = objects.get(shaderid) if material['m_Shader']['m_FileID'] == 0 else None
    shader_member = 'Media/resources.assets'
    if shader_obj is None:
        external = objects[materialid].assets_file.externals[material['m_Shader']['m_FileID'] - 1]
        external_name = external.path.replace('\\', '/').split('/')[-1]
        shader_member = next((name for name in archive.names if name.split('/')[-1].lower() == external_name.lower()))
        shader_obj = next((o for o in UnityPy.load(archive.read(shader_member)).objects if o.path_id == shaderid))
    shader = shader_obj.read_typetree()
    script = shader.get('m_Script', '')
    (ROOT / key / 'shader.txt').write_text(script, 'utf8')
    results[key] = dict(archive_sha256=sha(path), resources_sha256=sha(out / 'resources.assets'), font_id=fontid, glyphs=len(font['m_CharacterRects']), texture_format=texture['m_TextureFormat'], width=texture['m_Width'], height=texture['m_Height'], texture_metadata={k: v for k, v in texture.items() if k not in ['image data', 'm_PlatformBlob']}, font_metrics={k: v for k, v in font.items() if k not in ['m_CharacterRects', 'm_FontData']}, material_id=materialid, material=material, shader_id=shaderid, shader_member=shader_member, shader_name=shader.get('m_Name'), shader_script_chars=len(script), shader_raw_sha256=sha(shader_obj.get_raw_data()))
    print(key, 'font', fontid, 'glyphs', len(font['m_CharacterRects']), 'format', texture['m_TextureFormat'], (texture['m_Width'], texture['m_Height']), 'shader', shaderid, shader.get('m_Name'), flush=True)
assert results['preoutline']['resources_sha256'] == 'a2e0769050a96a4bf361afc792fa4a428145a217c128d2a4200509b98163d262'
assert results['preoutline']['glyphs'] == 14613
save(ROOT / 'source-materials.json', results)
save(DOC / 'Alpha8_原始填充与材质盘点.json', results)
log('已恢复与历史锁定哈希一致的14613字形描边前资源，并导出两作原版/当前材质供静态追踪；下一步比较Alpha8实际采样与原生阴影的小样。')
