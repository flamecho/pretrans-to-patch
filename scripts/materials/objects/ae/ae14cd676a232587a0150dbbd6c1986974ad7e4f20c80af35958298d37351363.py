"""Read only the original main/System assets needed for dictionary analysis."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import hashlib
import json
import struct
import sys
import lz4.block
from prepare_shini import B, Romfs, cnmt, main_nso, parse_romfs
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / '_sully_layout_review/native'
SOURCE = Path(_ptp_config.value('input_08540d5127'))

def main():
    WORK.mkdir(exist_ok=True)
    files = B.pfs0_list(str(SOURCE))
    entries = {n: (off, size) for n, off, size in files}
    keys = B.load_keys(ROOT / _ptp_config.value('credentials_709b68187a'))
    info, = [cnmt(SOURCE, off, keys) for n, off, _ in files if n.endswith('.cnmt.nca')]
    assert info['kind'] == 128 and info['title_id'] == 72161292326051840
    record, = [r for r in info['contents'] if r['kind'] == 1]
    off, size = entries[record['id'] + '.nca']
    tickets = {}
    with SOURCE.open('rb') as stream:
        for name, offset, length in files:
            if not name.endswith('.tik'):
                continue
            stream.seek(offset)
            blob = stream.read(length)
            path = WORK / Path(name).name
            path.write_bytes(blob)
            tickets[blob[672:688]] = path
    ticket = next(iter(tickets.values()), None)
    nca = B.Nca(str(SOURCE), keys, str(ticket) if ticket else None, off=off, size=size)
    try:
        assert nca.nca_size == record['bytes'] and nca.title_id == info['title_id']
        nso = main_nso(nca)
        (WORK / 'main').write_bytes(nso)
        flags = struct.unpack_from('<I', nso, 12)[0]
        segments = []
        total = 0
        for i in range(3):
            offset, memory, length = struct.unpack_from('<3I', nso, 16 + 16 * i)
            packed = struct.unpack_from('<I', nso, 96 + 4 * i)[0]
            chunk = nso[offset:offset + packed]
            chunk = lz4.block.decompress(chunk, uncompressed_size=length) if flags & 1 << i else chunk[:length]
            assert len(chunk) == length
            segments.append((memory, chunk))
            total = max(total, memory + length)
        flat = bytearray(total)
        for address, data in segments:
            flat[address:address + len(data)] = data
        (WORK / 'main.flat').write_bytes(flat)
        sid, = [i for i in range(4) if nca.fsh[i][8:12] == b'IVFC']
        reader = B.pick_romfs_reader(nca, sid)
        fs = nca.fsh[sid]
        levels = [struct.unpack_from('<QQI', fs, 24 + 24 * i) for i in range(6)]
        view = Romfs(reader.read, levels, fs[200:232])
        rom_files, _ = parse_romfs(view)
        name, offset, length = next((e for e in rom_files if e[0].upper().endswith('/SYSTEM.CPK')))
        system = view.read(offset, length)
        (WORK / 'SYSTEM_original.cpk').write_bytes(system)
        manifest = {'title_id': f'{nca.title_id:016X}', 'build_id': nso[64:96].hex(), 'main_sha256': hashlib.sha256(nso).hexdigest(), 'main_flat_sha256': hashlib.sha256(flat).hexdigest(), 'original_system_sha256': hashlib.sha256(system).hexdigest(), 'source': str(SOURCE), 'verified_romfs_blocks': len(view.checked), 'segments': [{'address': addr, 'length': len(data)} for addr, data in segments]}
        (WORK / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
        print(json.dumps(manifest, indent=2), flush=True)
    finally:
        nca.f.close()
if __name__ == '__main__':
    main()
