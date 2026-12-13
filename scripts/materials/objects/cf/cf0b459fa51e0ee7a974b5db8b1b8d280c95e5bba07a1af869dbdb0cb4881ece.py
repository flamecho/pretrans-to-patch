"""Fully consume this title's layouts and retain duplicate resource identities."""
from __future__ import annotations
import struct
from collections import defaultdict
from project import ROOT, SOURCE_ASSET, save, load, log, sha
import UnityPy

def read_layout(raw):
    position = 0

    def integer():
        nonlocal position
        value = struct.unpack_from('<i', raw, position)[0]
        position += 4
        return value

    def point():
        return [integer(), integer()]

    def string():
        nonlocal position
        length = integer()
        assert 0 <= length <= len(raw) - position
        value = raw[position:position + length].decode('utf-8')
        position += length
        return value
    count = integer()
    assert 0 <= count < 1000
    rows = []
    for _ in range(count):
        row = {'index': integer(), 'position': point(), 'type': string()}
        if row['type'] == 'board':
            row.update(name=string(), texture=string(), uv=point(), size=point())
        elif row['type'] in ('button', 'accessory', 'scrollbar'):
            row['resource'] = string()
        else:
            raise ValueError(row['type'])
        rows.append(row)
    return {'rows': rows, 'consumed': position, 'trailer_hex': raw[position:].hex()}

def main():
    env = UnityPy.load(str(SOURCE_ASSET))
    resource_names = defaultdict(list)
    for name, pointer in load(ROOT / 'extract/resource_manager.json')['m_Container']:
        if pointer['m_FileID'] == 4:
            resource_names[pointer['m_PathID']].append(name)
    inventory, layouts, scripts = ([], [], [])
    out = ROOT / 'extract/scripts_by_id'
    out.mkdir(exist_ok=True)
    for obj in env.objects:
        if obj.type.name != 'TextAsset':
            continue
        value = obj.read()
        raw = value.m_Script if isinstance(value.m_Script, bytes) else value.m_Script.encode('utf-8', 'surrogateescape')
        row = {'path_id': obj.path_id, 'name': value.m_Name, 'resources': resource_names[obj.path_id], 'length': len(raw)}
        if raw.startswith(b'\xff\xfe'):
            text = raw[2:].decode('utf-16-le')
            target = out / f'{obj.path_id}.txt'
            target.write_text(text, encoding='utf-8', newline='')
            row.update(carrier='script', path=str(target), sha256=sha(target))
            scripts.append(row)
        else:
            row['carrier'] = 'binary'
            if any((name.startswith('lte/resource/layout/') for name in row['resources'])):
                decoded = read_layout(raw)
                row['carrier'] = 'layout'
                layouts.append({**row, **decoded})
        inventory.append(row)
    save(ROOT / 'extract/textasset_inventory_by_id.json', inventory)
    save(ROOT / 'extract/layouts_decoded.json', layouts)
    selected = [x for x in layouts if any((term in x['name'].lower() for term in ('textbox', 'monologue', 'ifdate', 'af_si_adv', 'word', 'dialog', 'sp_dparts', 'sp_s')))]
    save(ROOT / 'extract/layouts_selected.json', selected)
    print('scripts', len(scripts), 'layouts', len(layouts))
    for row in selected:
        print(row['path_id'], row['name'], len(row['rows']), 'rows, trailing', len(row['trailer_hex']) // 2)
    log(f'按本作LayoutLoader声明行数解析{len(layouts)}个布局；原版读完声明行数即关闭，存在尾随旧字节，已原样记录。{len(scripts)}份剧本按对象ID保存。此前65为无尾随数据的子集，不能作为全部布局数。')
if __name__ == '__main__':
    main()
