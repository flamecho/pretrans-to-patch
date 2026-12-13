"""Map sideA metadata31 native consumers without changing a game resource."""
from pathlib import Path
import collections, json, struct, sys
P = Path(__file__).resolve().parent
sys.path.insert(0, str(P.parent))
from source_inventory import ROOT
import lz4.block
import numpy as np
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

def main():
    meta = (ROOT / 'romfs_v101/Data/Managed/Metadata/global-metadata.dat').read_bytes()
    h = struct.unpack_from('<64I', meta)
    names = meta[h[6]:h[6] + h[7]]

    def name(i):
        return names[i:names.index(0, i)].decode('utf8')
    nso = (ROOT / 'source_cache/main_v101').read_bytes()
    assert nso[:4] == b'NSO0'
    flags, = struct.unpack_from('<I', nso, 12)
    memory = bytearray()
    segments = []
    for i, p in enumerate((16, 32, 48)):
        off, addr, size = struct.unpack_from('<III', nso, p)
        compressed, = struct.unpack_from('<I', nso, 96 + i * 4)
        raw = nso[off:off + (compressed if flags & 1 << i else size)]
        if flags & 1 << i:
            raw = lz4.block.decompress(raw, uncompressed_size=size)
        assert len(raw) == size
        if len(memory) < addr:
            memory.extend(bytes(addr - len(memory)))
        memory[addr:addr + size] = raw
        segments.append(dict(segment=i, address=addr, bytes=size))
    methods = json.loads((P / 'metadata_methods.json').read_text('utf8'))
    types = json.loads((P / 'metadata_types.json').read_text('utf8'))
    images = []
    assert h[43] % 40 == 0
    bytype = {}
    for i in range(h[43] // 40):
        v = struct.unpack_from('<10I', meta, h[42] + i * 40)
        im = dict(id=i, name=name(v[0]), type_start=v[2], type_count=v[3])
        assert im['type_start'] + im['type_count'] <= len(types), im
        for ti in range(im['type_start'], im['type_start'] + im['type_count']):
            assert ti not in bytype
            bytype[ti] = im['name']
        images.append(im)
    ptrs = np.frombuffer(memory, count=len(memory) // 8, dtype='<u8')
    modules = {}
    for target in ('Assembly-CSharp.dll', 'Utage.dll', 'Unity.TextMeshPro.dll', 'UnityEngine.CoreModule.dll'):
        pos = memory.find(target.encode() + b'\x00')
        found = []
        while pos != -1:
            for off in np.flatnonzero(ptrs == pos) * 8:
                off = int(off)
                if off + 24 > len(memory):
                    continue
                count, array = struct.unpack_from('<QQ', memory, off + 8)
                expected = [m for m in methods if bytype.get(m['declaring_type']) == target]
                maximum = max((m['token'] & 16777215 for m in expected))
                if count != maximum or not 0 < array < len(memory) - count * 8:
                    continue
                pointers = np.frombuffer(memory, count=count, offset=array, dtype='<u8')
                if np.count_nonzero((pointers % 4 == 0) & (pointers < len(memory))) < count * 0.99:
                    continue
                found.append(dict(address=off, count=count, pointers=array))
            pos = memory.find(target.encode() + b'\x00', pos + 1)
        assert len(found) == 1, (target, found)
        modules[target] = found[0]
    addresses = collections.defaultdict(list)
    for method in methods:
        method['module'] = bytype.get(method['declaring_type'])
        module = modules.get(method['module'])
        if module:
            index = (method['token'] & 16777215) - 1
            assert 0 <= index < module['count']
            method['address'] = struct.unpack_from('<Q', memory, module['pointers'] + index * 8)[0]
            if method['address']:
                addresses[method['address']].append(method['type'] + '.' + method['name'])
    (P / 'main.mem').write_bytes(memory)
    (P / 'native_method_map.json').write_text(json.dumps(methods, ensure_ascii=False) + '\n', encoding='utf8')
    selected = {'InputName', 'InputNameInConfig', 'TextChecker', 'LanguageManager', 'LanguageManagerBase', 'AdvCharacterInfo', 'AdvPage', 'MyUguiSaveLoadItem', 'MyUtageSaveLoad', 'MyUguiSceneGalleryItem', 'DebugPrint', 'SystemUiDebugMenu'}
    chosen = [m for m in methods if m['type'] in selected]
    (P / 'native_selected_methods.json').write_text(json.dumps(chosen, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    (P / 'native_modules.json').write_text(json.dumps(dict(segments=segments, images=images, modules=modules, method_layout='metadata31 36B including returnParameterToken', image_layout='40B image;typeStart/typeCount are actual u32 at8/12', runtime_tested=False), ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    selected_disasm = []
    dis = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    sorted_addresses = sorted(addresses)
    for method in chosen:
        if method['type'] not in ('InputName', 'InputNameInConfig', 'TextChecker'):
            continue
        addr = method.get('address', 0)
        if not addr:
            continue
        end = next((a for a in sorted_addresses if a > addr), addr + 2000)
        lines = []
        for ins in dis.disasm(memory[addr:end], addr):
            suffix = ''
            if ins.mnemonic in ('b', 'bl') and ins.op_str.startswith('#'):
                target = int(ins.op_str[1:], 16)
                if target in addresses:
                    suffix = ' ; ' + ' | '.join(addresses[target])
            lines.append(f'{ins.address:x} {ins.mnemonic} {ins.op_str}{suffix}')
        selected_disasm.append(dict(method=method, disassembly=lines))
    literals = json.loads((P / 'metadata_literals.json').read_text('utf8'))
    refs = {}
    for i in (8860, 8875, 8901, 3586, 3587):
        needle = 2684354561 + i * 2
        refs[i] = dict(source=literals[i]['source'], storage=[hex(int(o) * 8) for o in np.flatnonzero(ptrs == needle)])
    (P / 'default_name_disassembly.json').write_text(json.dumps(selected_disasm, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    (P / 'native_literal_storage.json').write_text(json.dumps(refs, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    slots = {}
    for slot in (73689616, 73689624, 73689544, 73689552, 73690016, 73689576, 73689480):
        storage, = struct.unpack_from('<Q', memory, slot)
        encoded, = struct.unpack_from('<Q', memory, storage)
        assert encoded >= 2684354561 and (encoded - 2684354561) % 2 == 0
        index = (encoded - 2684354561) // 2
        assert index < len(literals)
        slots[hex(slot)] = dict(storage=hex(storage), literal=index, source=literals[index]['source'])
    (P / 'native_default_slots.json').write_text(json.dumps(slots, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('modules', modules, 'selected methods', len(chosen), 'disassembled', len(selected_disasm), 'literals', refs, 'slots', slots)
if __name__ == '__main__':
    main()
