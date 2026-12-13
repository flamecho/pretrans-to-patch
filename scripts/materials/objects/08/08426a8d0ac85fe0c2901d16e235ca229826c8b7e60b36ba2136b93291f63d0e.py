# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
import argparse
import struct
import subprocess
import sys
from pathlib import Path
import bktr_romfs
import nsp_nca_romfs
TITLE_ID = 72258667516911616
PATCHED_SCRIPTS = {'001-05.bin', '002-22.bin', '005-10.bin', '005-23.bin', '109-06.bin'}

def copy_member(source, offset, size, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    with source.open('rb') as reader, destination.open('wb') as writer:
        reader.seek(offset)
        remaining = size
        while remaining:
            chunk = reader.read(min(8 << 20, remaining))
            if not chunk:
                raise RuntimeError(f'truncated NSP member: {destination.name}')
            writer.write(chunk)
            remaining -= len(chunk)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('base_nsz', type=Path)
    parser.add_argument('update_nsz', type=Path)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--keys', type=Path, required=True)
    parser.add_argument('--nsz', type=Path, required=True)
    args = parser.parse_args()
    work = args.work.resolve()
    if work.exists() and any(work.iterdir()):
        raise RuntimeError(f'work directory must be empty: {work}')
    work.mkdir(parents=True, exist_ok=True)
    subprocess.run([str(args.nsz), '-D', '-o', str(work), str(args.base_nsz), str(args.update_nsz)], check=True)
    base_nsp = work / f'{args.base_nsz.stem}.nsp'
    update_nsp = work / f'{args.update_nsz.stem}.nsp'
    if not base_nsp.is_file() or not update_nsp.is_file():
        raise RuntimeError('NSZ decompression did not produce both NSP files')
    keys, key_path = bktr_romfs.pick_keys(str(args.keys))
    base, base_program, base_header, romfs = nsp_nca_romfs.open_romfs(str(base_nsp), keys)
    title_id = struct.unpack_from('<Q', base_header, 528)[0]
    if title_id != TITLE_ID:
        raise RuntimeError(f'unexpected base title ID: {title_id:016X}')
    game_root = work / 'romfs'
    selected_files = 0
    for kind, path, offset, size in romfs.entries():
        relative = path.lstrip('/')
        if kind != 'file' or not (relative.startswith('Data/StreamingAssets/Adv/Bin/') or relative.startswith('Data/StreamingAssets/Adv/Tbl/')):
            continue
        destination = game_root.joinpath(*relative.split('/'))
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(romfs.file_bytes(offset, size))
        selected_files += 1
    base_section = work / 'base_romfs_section.bin'
    section_size = romfs.sec_end - romfs.sec_off
    layer_start = -romfs.ivfc_data_off
    with base_section.open('wb') as writer:
        position = 0
        while position < section_size:
            size = min(8 << 20, section_size - position)
            writer.write(romfs.dec(layer_start + position, size))
            position += size
    update = nsp_nca_romfs.Nsp(str(update_nsp))
    patch_entry = max((entry for entry in update.entries if entry[0].endswith('.nca') and 'cnmt' not in entry[0].lower()), key=lambda entry: entry[2])
    ticket_entry = next((entry for entry in update.entries if entry[0].endswith('.tik')), None)
    if ticket_entry is None:
        raise RuntimeError('update NSP has no ticket')
    patch_nca = work / patch_entry[0]
    ticket = work / ticket_entry[0]
    copy_member(update_nsp, patch_entry[1], patch_entry[2], patch_nca)
    copy_member(update_nsp, ticket_entry[1], ticket_entry[2], ticket)
    patch = bktr_romfs.BktrRomfs(str(patch_nca), str(base_section), keys, str(ticket))
    patch_title_id = patch.nca.title_id
    if patch_title_id != TITLE_ID:
        raise RuntimeError(f'unexpected update NCA title ID: {patch_title_id:016X}')
    changed_scripts = {name for directory, name, offset, size in patch.changed() if name.lower().endswith('.bin') and directory.replace('\\', '/').lower() == 'data/streamingassets/adv/bin'}
    if changed_scripts != PATCHED_SCRIPTS:
        raise RuntimeError(f'unexpected updated Adv scripts: {sorted(changed_scripts)}')
    bin_dir = game_root / 'Data' / 'StreamingAssets' / 'Adv' / 'Bin'
    records = {(directory.replace('\\', '/').lower(), name.lower()): (directory, name, offset, size) for directory, name, offset, size in patch.files}
    for name in sorted(PATCHED_SCRIPTS):
        record = records['data/streamingassets/adv/bin', name.lower()]
        data = patch.open_file(record)
        (bin_dir / name).write_bytes(data)
    scripts = list(bin_dir.glob('*.bin'))
    tables = list((game_root / 'Data' / 'StreamingAssets' / 'Adv' / 'Tbl').glob('*.json'))
    if len(scripts) != 295 or len(tables) != 28 or selected_files != 324:
        raise RuntimeError(f'unexpected Adv resource counts: files={selected_files}, scripts={len(scripts)}, tables={len(tables)}')
    print('title', f'{title_id:016X}', 'base_program', base_program[0], 'base_romfs_section', section_size, 'Adv_files', selected_files, 'scripts', len(scripts), 'tables', len(tables), 'updated_scripts', len(changed_scripts), 'keys', key_path, 'output', game_root)
if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        raise
