raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b1c821ee4a as _ptp_config
from pathlib import Path
import hashlib
import struct
import sys
SCRIPTS = Path(_ptp_config.value('input_a14f3deefe'))
sys.path[:0] = [str(SCRIPTS), _ptp_config.value('input_1ec71d30da')]
import bktr_romfs as B
from night_ns_resources import ResourceReader
from nso_x import lz4_block

def prepare(work):
    """Read only four RomFS files and the verified main NSO from the source XCI."""
    from _lib import gss_lsdarc as arc
    root = Path(work)
    resources = root / 'resources'
    resources.mkdir(parents=True, exist_ok=True)
    source = next(Path(_ptp_config.value('input_78995be350')).glob('*DistortedCode*.xci'))
    reader = ResourceReader(source, root)
    found_main = False
    try:
        assert reader.nca.title_id == 72261485192339456
        for name in ('SCRDATA.BIN', 'SCRDATA.ARC', 'FONTDATA.BIN', 'FONTDATA.ARC'):
            (resources / name).write_bytes(reader.read(name))
        nca = reader.nca
        for sid, (start, end) in enumerate(nca.secs):
            if end <= start or nca.fsh[sid][8:12] == b'IVFC':
                continue
            fs = nca.fsh[sid]
            for key in nca.alt_keys:
                data = B.SecReader(nca, sid, key=key).read(0, end - start)
                off = data.find(b'PFS0')
                if off < 0:
                    continue
                count, string_size = struct.unpack_from('<II', data, off + 4)
                if count > 20 or string_size > 10000:
                    continue
                block_size, level_count = struct.unpack_from('<II', fs, 40)
                regions = [struct.unpack_from('<QQ', fs, 48 + i * 16) for i in range(level_count)]
                hash_offset, hash_size = regions[0]
                table = data[hash_offset:hash_offset + hash_size]
                assert hashlib.sha256(table).digest() == fs[8:40]
                data_offset, data_size = regions[-1]
                for index, block_offset in enumerate(range(0, data_size, block_size)):
                    chunk = data[data_offset + block_offset:data_offset + min(block_offset + block_size, data_size)]
                    assert hashlib.sha256(chunk).digest() == table[index * 32:index * 32 + 32]
                assert off == data_offset
                names = off + 16 + count * 24
                payload = names + string_size
                for i in range(count):
                    rel, size, name_offset, _ = struct.unpack_from('<QQII', data, off + 16 + i * 24)
                    name_end = data.index(b'\x00', names + name_offset)
                    name = data[names + name_offset:name_end].decode('utf-8')
                    if name != 'main':
                        continue
                    blob = data[payload + rel:payload + rel + size]
                    (root / 'main').write_bytes(blob)
                    flags = struct.unpack_from('<I', blob, 12)[0]
                    flat = bytearray()
                    for k, at in enumerate((16, 32, 48)):
                        file_offset, address, length = struct.unpack_from('<III', blob, at)
                        compressed = struct.unpack_from('<I', blob, 96 + k * 4)[0]
                        segment = blob[file_offset:file_offset + (compressed if flags & 1 << k else length)]
                        if flags & 1 << k:
                            segment = lz4_block(segment, length)
                        assert len(segment) == length
                        digest = blob[160 + k * 32:192 + k * 32]
                        assert not any(digest) or hashlib.sha256(segment).digest() == digest
                        if len(flat) < address:
                            flat.extend(b'\x00' * (address - len(flat)))
                        flat.extend(segment)
                    (root / 'main.flat').write_bytes(flat)
                    found_main = True
                break
    finally:
        reader.close()
    assert found_main
    entries, data = arc.load(resources / 'FONTDATA.BIN', resources / 'FONTDATA.ARC')
    for entry in entries:
        blob = arc.unpack_entry(data, entry)
        assert len(blob) == entry['usz']
        (root / (entry['name'] + '.bin')).write_bytes(blob)
    print('Prepared verified script archive, four font resources, and main NSO', flush=True)
if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, default=Path(__file__).resolve().parents[1] / _ptp_config.value('input_d4bef11196'))
    args = parser.parse_args()
    prepare(args.work)
