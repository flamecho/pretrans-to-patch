raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from continue_native_v011 import *

def inventory():
    prev = json.loads((EVIDENCE / 'texture_previews.json').read_text(encoding='utf-8'))
    for i, r in enumerate(prev):
        print(i, r['member'].split('/')[-1], r['path_id'], r['name'])

def sprites():
    ids = set(map(int, sys.argv[2:]))
    prev = json.loads((EVIDENCE / 'texture_previews.json').read_text(encoding='utf-8'))
    members = {prev[i]['member'] for i in ids}
    out = []
    dump = BUILD11 / 'sprite_previews'
    dump.mkdir(exist_ok=True)
    for member in sorted(members):
        env = UnityPy.load(str(SOURCE / member))
        for obj in env.objects:
            if obj.type.name != 'Sprite':
                continue
            tree = obj.read_typetree()
            rd = tree.get('m_RD', {})
            r = {'member': member, 'path_id': obj.path_id, 'name': tree['m_Name'], 'rect': tree.get('m_Rect'), 'rd': rd, 'render_data_key': tree.get('m_RenderDataKey'), 'atlas': tree.get('m_SpriteAtlas')}
            out.append(r)
        for obj in env.objects:
            if obj.type.name == 'SpriteAtlas':
                tr = obj.read_typetree()
                save_json(dump / (Path(member).stem + '_atlas_' + str(obj.path_id) + '.json'), tr)
    out = json.loads(json.dumps(out, ensure_ascii=False, default=lambda x: {'bytes_hex': x.hex()} if isinstance(x, bytes) else str(x)))
    save_json(BUILD11 / 'sprite_inventory_v013.json', out)
    for r in out:
        print(r['member'].split('/')[-1], r['path_id'], r['name'], r['rd'].get('textureRect'))

def atlas_inventory():
    inv = json.loads((EVIDENCE / 'builtin_image_inventory.json').read_text(encoding='utf-8'))
    for r in inv:
        if r['type'] == 'Texture2D' and ('sactx' in r['name'] or any((w in r['name'].lower() for w in ('caution', 'copyright', 'title', 'name')))):
            print(r['member'], r['path_id'], r['name'])

def names():
    r = json.loads((BUILD11 / 'ui_sprite_carriers_v013.json').read_text(encoding='utf-8'))
    (BUILD11 / 'sprite_names_compact_v013.txt').write_text('\n'.join(('{}\t{}\t{}\t{}'.format(x['index'], x['name'], x['size'], x['member']) for x in r)), encoding='utf-8')
    print([(x['index'], x['name']) for x in r if x['packing_mode'] == 0])
if __name__ == '__main__':
    {'inventory': inventory, 'sprites': sprites, 'atlases': atlas_inventory, 'names': names}[sys.argv[1]]()
