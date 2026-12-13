"""Verified base-NSP plus BKTR resource intake using the extraction skill reader."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_7959bc26cb as _ptp_config
from pathlib import Path
import hashlib
import json
import struct
import sys
ROOT = Path(__file__).resolve().parent
SCRIPTS = Path(_ptp_config.value('input_66085ca5dc'))
sys.path.insert(0, str(SCRIPTS))
import bktr_romfs as B
from _lib import hoshioji_romfs as H
from nsp_plainromfs import parse_romfs
from intake import REPORT, progress, save

def ticket_for(path, entries, prefix):
    tickets = [(name, offset, size) for name, offset, size in entries if name.endswith('.tik')]
    if not tickets:
        return None
    assert len(tickets) == 1
    name, offset, size = tickets[0]
    out = ROOT / 'private_metadata' / (prefix + '.tik')
    out.parent.mkdir(exist_ok=True)
    with path.open('rb') as stream:
        stream.seek(offset)
        out.write_bytes(stream.read(size))
    return out

def open_package(path, keys, prefix):
    entries = B.pfs0_list(str(path))
    meta, = [entry for entry in entries if '.cnmt.' in entry[0]]
    cnmt = H.cnmt(path, meta[1], keys)
    program, = [entry for entry in cnmt['contents'] if entry['kind'] == 1]
    entry, = [item for item in entries if item[0] == program['id'] + '.nca']
    ticket = ticket_for(path, entries, prefix)
    nca = B.Nca(str(path), keys, str(ticket) if ticket else None, off=entry[1], size=entry[2])
    check = H.check_program(nca, program)
    assert check['cnmt_match'], 'Program NCA hash differs from CNMT'
    return (nca, cnmt, check)

def main():
    ui_only = '--ui' in sys.argv[1:]
    sources = sorted((ROOT / 'packages').glob('*.nsp'))
    base_path, = [p for p in sources if '[v0]' in p.name]
    patch_path, = [p for p in sources if '[v131072]' in p.name]
    keys = B.load_keys(_ptp_config.value('input_d7c679d761'))
    base_nca, application, base_hash = open_package(base_path, keys, 'base')
    update_nca = None
    try:
        assert application['kind'] == 128 and application['title_id'] == 72161704290615296
        bi, = [i for i in range(4) if base_nca.fsh[i][3] == 3]
        base_section = B.pick_romfs_reader(base_nca, bi)
        levels = [struct.unpack_from('<QQI', base_nca.fsh[bi], 24 + i * 24) for i in range(6)]
        base = H.Romfs(base_section.read, levels, base_nca.fsh[bi][200:232])
        base_files, _ = parse_romfs(base)
        update_nca, update, update_hash = open_package(patch_path, keys, 'update')
        assert update['kind'] == 129 and update['related_id'] == application['title_id']
        assert update['title_id'] == application['related_id']
        assert update_nca.title_id == base_nca.title_id
        ui, = [i for i in range(4) if update_nca.fsh[i][4] == 4]
        patch = H.Patch(update_nca, ui, base_section)
        ulevels = [struct.unpack_from('<QQI', update_nca.fsh[ui], 24 + i * 24) for i in range(6)]
        assert patch.romfs == ulevels[-1][0]
        view = H.Romfs(patch.vread, ulevels, update_nca.fsh[ui][200:232])
        files, _ = parse_romfs(view)
        inventory = [{'name': name, 'size': size} for name, _, size in files]
        save(REPORT / '实际更新RomFS目录.json', inventory)
        selected = []
        for name, offset, size in files:
            filename = Path(name).name
            if ui_only:
                if not filename.endswith(('.nxonnx32.bea', '.nxonnx32.jaJP.bea')):
                    continue
                if filename.startswith(('texture~', 'static~', 'script.', 'script~', 'font.', 'lua.')):
                    continue
            elif filename != 'boot.lua' and (not filename.startswith(('lua.', 'static~', 'script.', 'script~', 'font.', 'layout.', 'layout~'))):
                continue
            relative = Path(name)
            assert not relative.is_absolute() and '..' not in relative.parts
            data = view.read(offset, size)
            output = ROOT / ('original_ui_romfs' if ui_only else 'original_romfs') / relative
            output.parent.mkdir(parents=True, exist_ok=True)
            assert not output.exists(), 'Original stage exists: inspect before retrying'
            output.write_bytes(data)
            selected.append({'name': name, 'size': size, 'sha256': hashlib.sha256(data).hexdigest()})
            print('RESOURCE', size, name, flush=True)
        manifest = {'title_id': f"{application['title_id']:016X}", 'base_version': application['version'], 'update_version': update['version'], 'base_program_hash': base_hash, 'update_program_hash': update_hash, 'base_file_count': len(base_files), 'effective_file_count': len(files), 'relocations': len(patch.relocs), 'subsections': len(patch.subs), 'verified_ivfc_blocks': len(view.checked), 'verified_ivfc_hash_blocks': len(view.hash_checked), 'selected_resources': selected, 'runtime_tested': False}
        save(REPORT / ('界面结构资源核验.json' if ui_only else '原版与更新合并资源核验.json'), manifest)
        progress('已核对本体/更新CNMT、Program NCA完整哈希和所读资源IVFC链；解出文本/字体依赖或补充界面结构，原始包未改动。')
    finally:
        base_nca.f.close()
        if update_nca is not None:
            update_nca.f.close()
if __name__ == '__main__':
    main()
