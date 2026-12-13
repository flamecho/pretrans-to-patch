"""Verify source identities, chosen font provenance, and original native inputs."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
WORK = Path(_ptp_config.value('input_ef3c0739b2'))
REPORT = Path(_ptp_config.value('input_33dba0292c'))
SHARED = Path(_ptp_config.value('input_ce89f57f6f'))
SOURCE = Path(_ptp_config.value('input_d6058a2be1'))
SCRIPTS = Path(_ptp_config.value('input_1846fc3415'))
sys.path.insert(0, str(SCRIPTS))
import bktr_romfs as B
from _lib.hoshioji_romfs import Romfs, cnmt, check_program
from nca_stream_romfs import SecRomfs, parse_romfs, parse_xci
import lz4.block

def sha(data):
    return hashlib.sha256(data).hexdigest()

def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def main():
    entries = {name: (off, size) for name, off, size in parse_xci(str(SOURCE))}
    meta, = [name for name in entries if name.endswith('.cnmt.nca')]
    keys = B.load_keys(_ptp_config.value('input_ca665d3ba7'))
    info = cnmt(SOURCE, entries[meta][0], keys)
    assert info['title_id'] == 72227331688488960 and info['version'] == 0
    program, = [r for r in info['contents'] if r['kind'] == 1]
    off, size = entries[program['id'] + '.nca']
    nca = B.Nca(str(SOURCE), keys, off=off, size=size)
    try:
        assert nca.title_id == info['title_id']
        check = check_program(nca, program)
        assert check['cnmt_match']
        print('Program NCA matches source CNMT', check['sha256'], flush=True)
        sid, = [i for i, f in enumerate(nca.fsh) if f[8:12] == b'IVFC']
        fs = nca.fsh[sid]
        levels = [struct.unpack_from('<QQI', fs, 24 + i * 24) for i in range(6)]
        raw = B.pick_romfs_reader(nca, sid)
        verified = Romfs(raw.read, levels, fs[200:232])

        class View:

            def read(self, section, offset, length):
                return verified.read(offset - levels[-1][0], length)
        view = View()
        view.levels = {sid: (b'IVFC', levels, struct.unpack_from('<QQ', fs, 376))}
        romfs = SecRomfs(view, sid)
        files, _ = parse_romfs(romfs)
        selected = {}
        for name, offset, length in files:
            if not (name == 'Data/CORE.lzs' or name.startswith('Data/SCD/') or re.fullmatch('resource/shader/FontRender_[vp]s\\.nvn', name)):
                continue
            data = romfs.read(offset, length)
            path = WORK / 'romfs' / name
            assert path.is_file() and path.read_bytes() == data, name
            selected[name] = {'bytes': length, 'sha256': sha(data)}
        assert len(selected) == 358
        native = (WORK / 'exefs/main').read_bytes()
        assert native[:4] == b'NSO0'
        flags = struct.unpack_from('<I', native, 12)[0]
        flat = bytearray()
        segments = []
        for index, header in enumerate((16, 32, 48)):
            start, addr, decoded_size = struct.unpack_from('<III', native, header)
            compressed_size = struct.unpack_from('<I', native, 96 + index * 4)[0]
            data = native[start:start + (compressed_size if flags & 1 << index else decoded_size)]
            if flags & 1 << index:
                data = lz4.block.decompress(data, uncompressed_size=decoded_size)
            assert len(data) == decoded_size
            if flags & 8 << index:
                assert hashlib.sha256(data).digest() == native[160 + index * 32:192 + index * 32]
            assert len(flat) <= addr
            flat.extend(b'\x00' * (addr - len(flat)))
            flat.extend(data)
            segments.append({'segment': index, 'address': addr, 'bytes': len(data), 'sha256': sha(data)})
        (WORK / 'main.flat').write_bytes(flat)
        source_summary = {'title_id': f"{info['title_id']:016X}", 'version': info['version'], 'program': check, 'verified_resource_count': len(selected), 'romfs_files': len(files), 'resources': selected, 'verified_ivfc_data_blocks': len(verified.checked), 'main_nso': {'sha256': sha(native), 'build_id': native[64:96].hex(), 'segments': segments}, 'runtime_tested': False}
        save(REPORT / 'source-verification.json', source_summary)
    finally:
        nca.f.close()
    official = json.loads((SHARED / 'official-source-verification.json').read_text('utf-8-sig'))
    serif = []
    for row in official:
        path = SHARED / row['name']
        data = path.read_bytes()
        blob = hashlib.sha1(f'blob {len(data)}\x00'.encode() + data).hexdigest()
        assert blob == row['official_blob_sha1'] and len(data) == row['bytes']
        serif.append({**row, 'sha256': sha(data), 'provenance': 'Existing official-release cache; matches current official Git blob SHA-1 and byte size at tag 2.003R.'})
    release = json.loads((SHARED / 'wenkai-official-release.json').read_text('utf-8-sig'))
    wenkai = []
    for row in release['assets']:
        if row['name'] not in ('LXGWWenKai-Regular.ttf', 'LXGWWenKai-Medium.ttf'):
            continue
        path = SHARED / row['name']
        data = path.read_bytes()
        assert len(data) == row['size'] and row['digest'] == 'sha256:' + sha(data)
        wenkai.append({'name': row['name'], 'bytes': len(data), 'sha256': sha(data), 'download_url': row['browser_download_url'], 'release_tag': release['tag_name'], 'provenance': 'Existing official-release cache, verified against official release asset SHA-256 and size.'})
    save(SHARED / 'font-provenance.json', {'repository_serif': 'https://github.com/adobe-fonts/source-han-serif', 'serif_release': '2.003R', 'serif_files': serif, 'repository_wenkai': 'https://github.com/lxgw/LxgwWenKai', 'wenkai_release': release['tag_name'], 'wenkai_files': wenkai, 'licenses': {'SourceHanSerif': 'SIL OFL 1.1; LICENSE.txt', 'LXGWWenKai': 'SIL OFL 1.1; LICENSE-LXGWWenKai.txt'}, 'new_font_download_performed': False, 'online_official_metadata_checked': True})
    print('Official font cache identities verified', len(serif) + len(wenkai), flush=True)
if __name__ == '__main__':
    main()
