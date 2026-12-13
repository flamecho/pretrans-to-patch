"""Bounded read-only relocated NSO view for static consumers and CPU probes."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *

def image():
    original = (WORK / 'main.flat').read_bytes()
    mod = struct.unpack_from('<I', original, 4)[0]
    assert original[mod:mod + 4] == b'MOD0'
    dynamic_relative, bss_relative, bss_end_relative = struct.unpack_from('<3i', original, mod + 4)
    dynamic = mod + dynamic_relative
    end = mod + bss_end_relative
    assert len(original) <= end < 64 * 1024 * 1024
    tags = {}
    cursor = dynamic
    while True:
        tag, value = struct.unpack_from('<QQ', original, cursor)
        cursor += 16
        if not tag:
            break
        tags[tag] = value
        assert cursor < dynamic + 4096
    out = bytearray(end)
    out[:len(original)] = original
    relocs, unresolved = ([], [])
    tables = [(tags[7], tags[8])]
    if tags.get(23) and tags.get(2):
        tables.append((tags[23], tags[2]))
    assert tags[9] == 24 and tags[11] == 24
    for at, size in tables:
        for pos in range(at, at + size, 24):
            target, info, addend = struct.unpack_from('<QQq', original, pos)
            kind, symbol = (info & 4294967295, info >> 32)
            assert target + 8 <= len(out)
            value = None
            if kind == 1027:
                assert symbol == 0 and 0 <= addend < len(out)
                value = addend
            elif kind in (257, 1025, 1026):
                st_name, st_info, st_other, st_shndx, st_value, st_size = struct.unpack_from('<IBBHQQ', original, tags[6] + symbol * 24)
                if st_shndx:
                    value = st_value + addend
                else:
                    name_pos = tags[5] + st_name
                    name = original[name_pos:original.index(0, name_pos)].decode('ascii')
                    unresolved.append({'offset': target, 'type': kind, 'name': name})
            else:
                raise AssertionError(('unsupported relocation', kind, hex(pos)))
            if value is not None:
                struct.pack_into('<Q', out, target, value)
                relocs.append({'offset': target, 'type': kind, 'symbol': symbol, 'value': value})
    return (bytes(out), {'source_flat_sha256': sha(original), 'mapped_bytes': len(out), 'dynamic': dynamic, 'tags': tags, 'relocations': relocs, 'unresolved_external_symbols': unresolved, 'runtime_tested': False})

def main():
    import a64_refs
    from inspect_native import assembly
    data, report = image()
    dump('native_analysis/relocations.json', report)
    print('mapped', len(data), 'relocations', len(report['relocations']), 'external', len(report['unresolved_external_symbols']))
    pointers = [3058432, 3058440, 3058448, 3058512, 3057976, 3062864, 3064800]
    print('GOT', {hex(p): hex(struct.unpack_from('<Q', data, p)[0]) for p in pointers})
    nso = (WORK / 'exefs/main').read_bytes()
    text_len = struct.unpack_from('<I', nso, 24)[0]
    native = (WORK / 'main.flat').read_bytes()
    wanted = {550, 522, 500}
    leads = []
    for at in range(0, text_len, 4):
        word = struct.unpack_from('<I', native, at)[0]
        if word & 2139095040 == 1384120320 and (not word >> 21 & 3) and (word >> 5 & 65535 in wanted):
            leads.append({'at': at, 'value': word >> 5 & 65535, 'assembly': assembly(max(0, at - 32), 100)})
    dump('native_analysis/vm_binding_leads.json', leads)
    print(json.dumps(leads, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
