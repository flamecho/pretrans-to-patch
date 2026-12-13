raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_c2377310ae as _ptp_config
from dual_common import *
import zipfile
from collections import Counter
import UnityPy
log('开始按MAIN v0.2.3和FAN v0.2.0现有成品分别核对；冻结字形视觉、字号/度量和译文换行，实机存档尚未定因。仅隔离检查/构建，不安装或运行。')
verifier = get_zip_verifier()
reports = {}
for key, record in PACKAGES.items():
    source = RELEASES / record['name']
    assert sha(source) == record['sha256']
    zipproof = verifier.verify(source, 'manifest.json', [])
    with zipfile.ZipFile(source) as z:
        manifest = json.loads(z.read('manifest.json'))
        assert manifest['title_id'] == record['title_id']
        wanted = {f"app/{record['title_id']}/{rel}" for rel in RUNTIME}
        assert {n for n in z.namelist() if n.startswith('app/')} == wanted
        out = W / key
        out.mkdir(exist_ok=True)
        save(out / 'baseline-manifest.json', manifest)
        payload = []
        for name in sorted(wanted):
            data = z.read(name)
            target = out / name
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                assert sha(target) == sha(data)
            else:
                target.write_bytes(data)
            payload.append(dict(path=name, size=len(data), sha256=sha(data)))
    archive = Psarc(runtime_dir(key) / 'archive.psarc')
    stream = archive.read('Media/resources.assets.resS')
    media = W / key / 'Media'
    media.mkdir(exist_ok=True)
    for name, data in [('resources.assets', archive.read('Media/resources.assets')), ('resources.assets.resS', stream)]:
        target = media / name
        if target.exists():
            assert sha(target) == sha(data)
        else:
            target.write_bytes(data)
    env = UnityPy.load(str(media / 'resources.assets'))
    objects = {o.path_id: o for o in env.objects}
    fonts = []
    for obj in objects.values():
        if obj.type.name != 'Font':
            continue
        font = obj.read_typetree()
        fonts.append(dict(pid=obj.path_id, glyphs=len(font['m_CharacterRects']), fields={k: v for k, v in font.items() if k not in ['m_CharacterRects', 'm_FontData', 'm_KerningValues', 'm_Kerning']}, raw_sha256=sha(obj.get_raw_data())))
    texture = objects[10].read_typetree()
    atlas = raw_rgba(texture, stream)
    meta = {k: v for k, v in texture.items() if k not in ['image data', 'm_PlatformBlob']}
    counts = Counter((o.type.name for o in objects.values()))
    shaders = [dict(pid=o.path_id, sha256=sha(o.get_raw_data()), name=o.read_typetree().get('m_Name')) for o in objects.values() if o.type.name == 'Shader']
    reports[key] = dict(source=str(source), source_sha256=record['sha256'], title_id=record['title_id'], zip_check=zipproof, runtime_payloads=payload, psarc_members=archive.names, resources_bytes=len(archive.read('Media/resources.assets')), stream_bytes=len(stream), texture_metadata=meta, texture_inline_bytes=len(texture['image data']), rgba_sha256=sha(atlas.tobytes()), object_count=len(objects), object_types=dict(counts), fonts=fonts, shaders=shaders, runtime_tested=False)
    save(out / 'intake.json', reports[key])
    print(key, record['title_id'], 'format', texture['m_TextureFormat'], 'inline', len(texture['image data']), 'stream', texture['m_StreamData'], 'fonts', [(f['pid'], f['glyphs']) for f in fonts], flush=True)
save(DOC / '双作成品字库初检.json', reports)
save(W / 'intake.json', reports)
assert reports['main_v022']['rgba_sha256'] == reports['main_v023']['rgba_sha256'] == reports['fan_v020']['rgba_sha256']
log(_ptp_config.value('text_data_ce83b41b93'))
