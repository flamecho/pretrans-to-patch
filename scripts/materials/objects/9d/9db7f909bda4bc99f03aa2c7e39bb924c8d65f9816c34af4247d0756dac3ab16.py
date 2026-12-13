import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_9fd45dfefb'))
from revision_common import *
import struct, zipfile, mmap

def core_members(data):
    result = []
    for i in range(64):
        row = bytes(data[i * 64:(i + 1) * 64])
        name = row[16:64].split(b'\x00', 1)[0].decode('ascii')
        if not name:
            continue
        off, size = struct.unpack_from('<II', row, 4)
        assert off >= 4096 and off + size <= len(data), (name, off, size)
        result.append({'index': i, 'name': name, 'offset': off, 'bytes': size, 'header_hex': row.hex()})
    return result

def main():
    source = (WORK / 'original_CORE.dec').read_bytes()
    members = core_members(source)
    replacement = {p.name: p for directory in ('full_fonts', 'core_text_assets') for p in (WORK / directory).iterdir() if p.suffix in ('.DDS', '.BIN')}
    assert len(replacement) == 12 and set(replacement) <= set((m['name'] for m in members))
    output = WORK / 'release_CORE.dec'
    header = bytearray(source[:4096])
    audit = []
    with output.open('wb') as target:
        target.write(header)
        for m in members:
            padding = -target.tell() % 128
            target.write(b'\x00' * padding)
            off = target.tell()
            original = source[m['offset']:m['offset'] + m['bytes']]
            data = replacement[m['name']].read_bytes() if m['name'] in replacement else original
            target.write(data)
            struct.pack_into('<II', header, m['index'] * 64 + 4, off, len(data))
            audit.append({'name': m['name'], 'index': m['index'], 'original_offset': m['offset'], 'output_offset': off, 'source_sha256': sha(original), 'output_sha256': sha(data), 'bytes': len(data), 'replaced': m['name'] in replacement, 'unchanged': original == data})
        target.seek(0)
        target.write(header)
    check = output.read_bytes()
    new_members = core_members(check)
    assert [(m['index'], m['name']) for m in new_members] == [(m['index'], m['name']) for m in members]
    undo = bytearray(check[:4096])
    for m, o, a in zip(new_members, members, audit, strict=True):
        data = check[m['offset']:m['offset'] + m['bytes']]
        assert sha(data) == a['output_sha256']
        h = bytearray.fromhex(m['header_hex'])
        struct.pack_into('<II', h, 4, o['offset'], o['bytes'])
        assert h.hex() == o['header_hex']
        if not a['replaced']:
            assert data == source[o['offset']:o['offset'] + o['bytes']]
    save(REPORT / 'core-build-validation.json', {'members': audit, 'original_members': len(members), 'replaced_members': len(replacement), 'source_sha256': sha(source), 'plain_output_sha256': sha(check), 'plain_output_bytes': len(check), 'alignment': 128, 'outer_header_preserved_except_offsets_and_lengths': True, 'runtime_tested': False})
    intake = json.loads((REPORT / 'source-baseline-intake.json').read_text('utf8'))
    control = 'atmosphere/contents/01009a60205de000/romfs/control.nacp'
    with zipfile.ZipFile(intake['baseline']['path']) as z:
        dest = WORK / 'release_payload' / control
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(z.read(control))
    progress('已按原生128字节对齐重建CORE：四套字体/字表及四张文字表共12项替换，其余51项逐字节保持；保留旧包control.nacp，正在压缩并准备最终回读。')
    print('CORE', len(check), 'members', len(members), 'replaced', len(replacement), flush=True)
if __name__ == '__main__':
    main()
