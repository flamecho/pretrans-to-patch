raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from common import *
import zipfile
import UnityPy
from title_psarc import Psarc
assert sha(BASE) == BASE_SHA
with zipfile.ZipFile(BASE) as z:
    manifest = json.loads(z.read('manifest.json'))
    save(W / 'baseline-manifest.json', manifest)
    print('baseline runtime', manifest['runtime_whitelist'])
    print('baseline supported files', json.dumps([i for i in manifest['files'] if i.get('runtime_payload')], ensure_ascii=False, indent=2))
baseline = OLD / 'accepted-v022/app' / TITLE / 'archive.psarc'
assert sha(baseline) == PAYLOAD['archive.psarc']
archive = Psarc(baseline)
out = W / 'baseline/Media'
out.mkdir(parents=True, exist_ok=True)
for name in ['resources.assets', 'resources.assets.resS']:
    target = out / name
    data = archive.read('Media/' + name)
    if target.exists():
        assert sha(target) == sha(data)
    else:
        target.write_bytes(data)
env = UnityPy.load(str(out / 'resources.assets'))
objects = {o.path_id: o for o in env.objects}
meta = objects[10].read_typetree()
print('texture', {k: v for k, v in meta.items() if k not in ['image data', 'm_PlatformBlob']})
font = objects[4384].read_typetree()
print('font glyphs', len(font['m_CharacterRects']))
streams = []
for name in archive.names:
    if not name.endswith('.assets'):
        continue
    current = env if name.endswith('/resources.assets') else UnityPy.load(archive.read(name))
    for obj in current.objects:
        if obj.type.name not in ['Texture2D', 'Mesh', 'AudioClip']:
            continue
        tree = obj.read_typetree()
        stream = tree.get('m_StreamData')
        if stream and stream.get('size'):
            streams.append(dict(member=name, pid=obj.path_id, type=obj.type.name, stream=stream))
save(W / 'baseline-stream-owners.json', streams)
print('stream owners', json.dumps(streams, ensure_ascii=False, indent=2))
original = Psarc(OLD / 'original/archive.psarc')
orig = UnityPy.load(original.read('Media/resources.assets'))
o = {x.path_id: x for x in orig.objects}
tree = o[10].read_typetree()
print('original texture', {k: v for k, v in tree.items() if k not in ['image data', 'm_PlatformBlob']})
save(W / 'original-texture-metadata.json', {k: v for k, v in tree.items() if k not in ['image data', 'm_PlatformBlob']})
log('锁定v0.2.2成品与三文件哈希；回读原版及当前资源、纹理与外置流引用。继续核定16位原生通道；未生成/安装候选。')
