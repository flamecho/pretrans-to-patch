"""Static layout/renderer evidence for this title only."""
import json
import struct
from pathlib import Path
from project import WORK, save, log

def read_layout(path):
    raw = Path(path).read_bytes()
    pos = 0

    def integer():
        nonlocal pos
        result = struct.unpack_from('<i', raw, pos)[0]
        pos += 4
        return result

    def point():
        return [integer(), integer()]

    def string():
        nonlocal pos
        length = integer()
        assert 0 <= length <= len(raw) - pos
        result = raw[pos:pos + length].decode('utf-8')
        pos += length
        return result
    count = integer()
    assert 0 <= count < 1000
    rows = []
    for _ in range(count):
        index = integer()
        xy = point()
        typ = string()
        row = {'index': index, 'position': xy, 'type': typ}
        if typ == 'board':
            row.update(name=string(), texture=string(), uv=point(), size=point())
        elif typ in {'button', 'accessory', 'scrollbar'}:
            row['resource'] = string()
        else:
            raise ValueError(typ)
        rows.append(row)
    return {'rows': rows, 'consumed': pos, 'length': len(raw), 'trailer_hex': raw[pos:].hex()}

def main():
    inventory = json.loads((WORK / 'textasset_inventory.json').read_text('utf-8'))
    resources = json.loads((WORK / 'resource_container.json').read_text('utf-8'))
    resource_by_id = {}
    for r in resources:
        if r['m_FileID'] == 4:
            resource_by_id.setdefault(r['m_PathID'], []).append(r['resource'])
    output = []
    errors = []
    for item in inventory:
        if item['carrier'] != 'layout':
            continue
        try:
            decoded = read_layout(item['path'])
        except Exception as e:
            errors.append({'path_id': item['path_id'], 'name': item['name'], 'error': str(e)})
            continue
        output.append({'path_id': item['path_id'], 'name': item['name'], 'resources': resource_by_id.get(item['path_id'], []), **decoded})
    save(WORK / 'layout_decoded.json', output)
    save(WORK / 'layout_decode_errors.json', errors)
    selected = [x for x in output if any((t in x['name'].lower() for t in ('textbox', 'dialog', 'tips', 'mobile', 'mail', 'if', 'memory', 'subscenario')))]
    save(WORK / 'layout_selected.json', selected)
    print('decoded', len(output), 'errors', len(errors))
    for x in selected:
        print(x['path_id'], x['name'], x['resources'], x['rows'])
    log(f'布局静态解析：按本作原生FileLoader读取{len(output)}个完整布局，另有{len(errors)}个非布局对象保留原样；正在核实文本框实际锚点、字号与逐字度量。')
if __name__ == '__main__':
    main()
