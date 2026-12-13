raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_040fbff805 as _ptp_config
from intake import B, Romfs
from analyze_resources import framework
import struct
import UnityPy
from project import *
record = load(WORK / 'intake.json')
entries = {n: (o, s) for n, o, s in B.pfs0_list(str(SOURCE))}
program = next((r for r in record['cnmt']['contents'] if r['kind'] == 1))
off, size = entries[program['id'] + '.nca']
keys = B.load_keys(str(ROOT / _ptp_config.value('credentials_c3784276d0')))
nca = B.Nca(str(SOURCE), keys, str(WORK / 'private/source.tik'), off=off, size=size)
try:
    sid, = [i for i, f in enumerate(nca.fsh) if f[8:12] == b'IVFC']
    fs = nca.fsh[sid]
    levels = [struct.unpack_from('<QQI', fs, 24 + i * 24) for i in range(6)]
    native = B.pick_romfs_reader(nca, sid)
    reader = Romfs(native.read, levels, fs[200:232])
    for row in load(WORK / 'romfs_inventory.json'):
        if row['path'] not in ['Data/Resources/unity default resources', 'Data/resources.resource']:
            continue
        out = WORK / 'original' / row['path']
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(reader.read(row['offset'], row['bytes']))
finally:
    nca.f.close()
env = UnityPy.load(str(WORK / 'original/Data/Resources/unity default resources'))
for obj in env.objects:
    if obj.type.name == 'Font':
        d = obj.read_typetree()
        print(obj.path_id, d['m_Name'], len(d['m_FontData']), len(d['m_CharacterRects']), d['m_FontNames'])
        if d['m_FontData']:
            out = WORK / 'font_inventory' / (str(obj.path_id) + '.ttf')
            out.write_bytes(bytes(d['m_FontData']))
        dd = {k: v for k, v in d.items() if k not in ('m_FontData', 'm_CharacterRects', 'm_KerningValues')}
        save(WORK / 'font_inventory' / ('builtin_' + str(obj.path_id) + '.json'), dd)
env = framework(WORK / 'original/Data/data.unity3d')

def hierarchy(obj):
    go = obj.assets_file.objects[obj.read_typetree()['m_GameObject']['m_PathID']]
    parts = [go.read_typetree()['m_Name']]
    while go:
        comp = go.read_typetree()['m_Component']
        tr = next((go.assets_file.objects[r['component']['m_PathID']] for r in comp if go.assets_file.objects[r['component']['m_PathID']].type.name in ('RectTransform', 'Transform')), None)
        if tr is None:
            break
        father = tr.read_typetree()['m_Father']['m_PathID']
        if not father:
            break
        tr = tr.assets_file.objects[father]
        go = tr.assets_file.objects[tr.read_typetree()['m_GameObject']['m_PathID']]
        parts.append(go.read_typetree()['m_Name'])
    return '/'.join(reversed(parts))
rows = []
for row in load(WORK / 'typed_resources.json')['original']['font_consumers']:
    obj = next((o for o in env.objects if o.path_id == row['id'] and o.assets_file.name == row['file']))
    d = row['tree']
    ref = d['m_FontData']['m_Font']
    if ref['m_PathID'] != 10102:
        continue
    rows.append({'file': row['file'], 'id': row['id'], 'hierarchy': hierarchy(obj), 'text': d['m_Text'], 'style': d['m_FontData'], 'font_external': obj.assets_file.externals[ref['m_FileID'] - 1].path})
save(WORK / 'builtin_consumers.json', rows)
print('builtin users', len(rows))
