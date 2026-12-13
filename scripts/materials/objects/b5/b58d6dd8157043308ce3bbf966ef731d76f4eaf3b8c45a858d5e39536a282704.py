"""Read this title's metadata-39 method map without launching its executable."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_50b437fb59 as _ptp_config
from pathlib import Path
import json
import struct
import sys
ROOT = Path(_ptp_config.value('input_fc36a32324'))
WORK = ROOT / 'nameplate_voice_revision_20261205'
sys.path.insert(0, str(ROOT / 'scripts'))
from probe_and_fix_literal_initialization_20261205 import original_image

def main():
    WORK.mkdir(exist_ok=True)
    data = (ROOT / 'source_unpack/source_assets/Data/Managed/Metadata/global-metadata.dat').read_bytes()
    assert struct.unpack_from('<II', data) == (4205910959, 39)
    sections = [struct.unpack_from('<III', data, 8 + index * 12) for index in range(31)]
    string_offset, string_size, _ = sections[2]

    def name(index):
        assert 0 <= index < string_size
        start = string_offset + index
        end = data.index(b'\x00', start)
        assert end < string_offset + string_size
        return data[start:end].decode('utf-8')
    types_struct = struct.Struct('<IIHHHHI8i8HII')
    methods_struct = struct.Struct('<IHHIIHI4H')
    images_struct = struct.Struct('<IIHIH5I')
    assert types_struct.size == 76 and methods_struct.size == 30 and (images_struct.size == 36)
    types = []
    for index in range(sections[19][2]):
        values = types_struct.unpack_from(data, sections[19][0] + index * 76)
        types.append({'index': index, 'name': name(values[0]), 'namespace': name(values[1]), 'method_start': values[8], 'method_count': values[15], 'field_start': values[7], 'field_count': values[17]})
    images = []
    for index in range(sections[20][2]):
        row = images_struct.unpack_from(data, sections[20][0] + index * 36)
        images.append({'name': name(row[0]), 'first_type': row[2], 'type_count': row[3]})
    raw, image = original_image()
    module_by_name = {}
    for assembly in images:
        needle = assembly['name'].encode('utf-8') + b'\x00'
        start = image.find(needle)
        if start < 0:
            continue
        position = -1
        while True:
            position = image.find(struct.pack('<Q', start), position + 1)
            if position < 0:
                break
            if position % 8 or position + 24 > len(image):
                continue
            count, pointers = struct.unpack_from('<QQ', image, position + 8)
            if 0 < count < 200000 and pointers > 0 and (pointers + count * 8 <= len(image)):
                table = struct.unpack_from(f'<{count}Q', image, pointers)
                if sum((0 <= pointer < 87943096 and pointer % 4 == 0 for pointer in table)) >= count * 0.99:
                    assert assembly['name'] not in module_by_name, assembly['name']
                    module_by_name[assembly['name']] = {'module': position, 'method_count': count, 'table': table}
    all_methods = []
    for index in range(sections[5][2]):
        row = methods_struct.unpack_from(data, sections[5][0] + index * 30)
        assert row[1] < len(types)
        type_definition = types[row[1]]
        assembly = next((entry for entry in images if entry['first_type'] <= row[1] < entry['first_type'] + entry['type_count']), None)
        assert assembly is not None
        rid = row[6] & 16777215
        module = module_by_name.get(assembly['name'])
        pointer = module['table'][rid - 1] if module and 0 < rid <= module['method_count'] else None
        all_methods.append({'index': index, 'name': name(row[0]), 'type_index': row[1], 'class': type_definition['name'], 'namespace': type_definition['namespace'], 'assembly': assembly['name'], 'token': row[6], 'parameter_count': row[10], 'address': pointer})
    selected = [row for row in all_methods if row['assembly'] in {'Assembly-CSharp.dll', 'Assembly-CSharp-firstpass.dll'} and any((word in (row['class'] + '.' + row['name']).lower() for word in ['voice', 'sound', 'audio', 'message', 'chara', 'cmsg']))]
    report = {'metadata_version': 39, 'type_count': len(types), 'method_count': len(all_methods), 'images': images, 'resolved_codegen_modules': len(module_by_name), 'methods': selected, 'layout_reference': "Cpp2IL development metadata classes; widths validated against this file's declared section counts/sizes"}
    (WORK / 'voice_method_inventory.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (WORK / 'all_method_addresses.json').write_text(json.dumps(all_methods, ensure_ascii=False), encoding='utf-8')
    (WORK / 'type_definitions.json').write_text(json.dumps(types, ensure_ascii=False), encoding='utf-8')
    print(json.dumps({'types': len(types), 'methods': len(all_methods), 'modules': len(module_by_name), 'selected_voice_related_methods': len(selected)}, ensure_ascii=False))
    for row in selected:
        if any((word in (row['class'] + '.' + row['name']).lower() for word in ['voice', 'playaudio', 'soundmanager'])):
            print(f"{(row['address'] if row['address'] is None else hex(row['address']))} {row['class']}.{row['name']} ({row['parameter_count']})")
if __name__ == '__main__':
    main()
