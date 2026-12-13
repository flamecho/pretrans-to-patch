from pathlib import Path
import struct, json, collections
ROOT = Path(__file__).resolve().parents[1]

def load():
    meta = (ROOT / 'romfs_v102/Data/Managed/Metadata/global-metadata.dat').read_bytes()
    h = struct.unpack_from('<95I', meta)
    names = meta[h[8]:h[8] + h[9]]

    def s(i):
        assert 0 <= i < len(names)
        return names[i:names.index(0, i)].decode('utf8')
    types = []
    for i in range(h[61]):
        raw = meta[h[59] + i * 76:h[59] + (i + 1) * 76]
        ni, ns = struct.unpack_from('<II', raw)
        types.append(dict(id=i, name=s(ni), namespace=s(ns), raw=raw.hex()))
    images = []
    for i in range(h[64]):
        vals = struct.unpack_from('<9I', meta, h[62] + 36 * i)
        type_start, type_count = struct.unpack_from('<HH', meta, h[62] + 36 * i + 8)
        assert type_start + type_count <= len(types)
        images.append(dict(id=i, name=s(vals[0]), values=vals, type_start=type_start, type_count=type_count))
    bytype = {}
    for im in images:
        for i in range(im['type_start'], im['type_start'] + im['type_count']):
            bytype[i] = im['name']
    methods = []
    for i in range(h[19]):
        vals = struct.unpack_from('<IHHIiHIHHHH', meta, h[17] + i * 30)
        name, decl, ret, returntoken, parm, generic, token, flags, iflags, slot, count = vals
        t = types[decl]
        methods.append(dict(id=i, name=s(name), decl=decl, type=t['name'], namespace=t['namespace'], module=bytype.get(decl), token=token, flags=flags, slot=slot, param_start=parm, param_count=count, return_type=ret))
    mem = (ROOT / 'native_ui/main.mem').read_bytes()
    import numpy as np
    ptrs = np.frombuffer(mem[:len(mem) // 8 * 8], dtype='<u8')
    modules = {}
    for im in images:
        if im['name'] not in ('Assembly-CSharp.dll', 'Utage.dll', 'Unity.TextMeshPro.dll'):
            continue
        needle = im['name'].encode() + b'\x00'
        offset = mem.find(needle)
        refs = []
        while offset != -1:
            for ref in np.flatnonzero(ptrs == offset) * 8:
                ref = int(ref)
                if ref % 8 == 0 and ref + 32 <= len(mem):
                    cnt, arr = struct.unpack_from('<QQ', mem, ref + 8)
                    if 0 < cnt < 100000 and 0 < arr < len(mem) - cnt * 8:
                        values = np.frombuffer(mem, count=cnt, offset=arr, dtype='<u8')
                        if np.count_nonzero((values % 4 == 0) & (values < len(mem))) > cnt * 0.99:
                            refs.append(dict(addr=ref, count=cnt, pointers=arr))
            offset = mem.find(needle, offset + 1)
        if refs:
            modules[im['name']] = refs
    for m in methods:
        c = modules.get(m['module'], [])
        if len(c) == 1:
            idx = (m['token'] & 16777215) - 1
            if 0 <= idx < c[0]['count']:
                m['address'] = struct.unpack_from('<Q', mem, c[0]['pointers'] + idx * 8)[0]
    return (types, images, methods, modules)
if __name__ == '__main__':
    types, images, methods, modules = load()
    (ROOT / 'native_ui/native_method_map.json').write_text(json.dumps(methods, ensure_ascii=False), encoding='utf8')
    (ROOT / 'native_ui/native_module_map.json').write_text(json.dumps(modules, indent=2), encoding='utf8')
    print('types', len(types), 'methods', len(methods), 'addressed', sum(('address' in m for m in methods)))
    print('modules', modules)
    for m in methods:
        if m['type'] in ('InputName', 'LanguageManager', 'MyUguiMessageWindow', 'TextMeshProNovelText', 'SwitchKeyBoardConfig'):
            print(m)
