"""Read-only source access; extract selected original effective resources for preview."""
import _ptp_source_config_62ffe8f04c as _ptp_config
import hashlib
import json
import struct
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent
SKILL = Path(_ptp_config.value('input_7275b16ced'))
sys.path[:0] = [str(SKILL / 'vn-custom-bytecode-text/scripts'), str(SKILL / 'pretrans-to-patch/dependencies/python/cp313-win_amd64')]
import bktr_romfs as B
from _lib.hoshioji_romfs import PlainSection, Romfs
from _lib.stc_romfs import Compressed, CompressedPatch, open_program
from nsp_plainromfs import parse_romfs
SOURCE = Path(_ptp_config.value('input_f9b3e58253'))
TARGET = 72263753106464768

def open_effective():
    keys = B.load_keys(_ptp_config.value('input_041e42dc2f'))
    base_path, = SOURCE.glob('*[[]v1.0.0].nsp')
    update_path, = SOURCE.glob('*0100BB80260C2800*.nsp')
    cache = ROOT / 'source_cache'
    cache.mkdir(exist_ok=True)
    base, base_meta = open_program(base_path, cache, keys, 'base')
    update, update_meta = open_program(update_path, cache, keys, 'update')
    assert base_meta['title_id'] == base.title_id == update.title_id == TARGET
    assert base_meta['kind'] == 128 and base_meta['version'] == 0
    assert update_meta['kind'] == 129 and update_meta['version'] == 131072
    assert update_meta['related_id'] == TARGET and update_meta['title_id'] == base_meta['related_id'] == TARGET + 2048
    assert base_meta['program_hash']['cnmt_match'] and update_meta['program_hash']['cnmt_match']
    bi, = [i for i, fs in enumerate(base.fsh) if fs[3] == 3]
    ui, = [i for i, fs in enumerate(update.fsh) if fs[3] == 3 and fs[4] == 4]

    def level_reader(section, fs):
        levels = [struct.unpack_from('<QQI', fs, 24 + i * 24) for i in range(6)]
        return Romfs(section, levels, fs[200:232])
    bs = PlainSection(base, bi)
    original = Compressed(level_reader(bs.read, base.fsh[bi]), base.fsh[bi])
    reloc = CompressedPatch(update, ui, bs)
    effective = Compressed(level_reader(reloc.vread, update.fsh[ui]), update.fsh[ui])
    return (original, effective, base, update, base_meta, update_meta, reloc)

def record_file(path, raw, manifest, name):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError(f'Existing extract differs: {path}')
    else:
        with path.open('xb') as f:
            f.write(raw)
    manifest[name] = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def main():
    original, effective, base, update, base_meta, update_meta, reloc = open_effective()
    pre, _ = parse_romfs(original)
    files, _ = parse_romfs(effective)
    assert len({x[0] for x in files}) == len(files)
    lookup = {name: (offset, size) for name, offset, size in files}
    print('RomFS verified: base', len(pre), 'effective', len(files), flush=True)
    hashes = {}
    asset_root = ROOT / 'romfs_v102'
    for name, (offset, size) in lookup.items():
        p = Path(name)
        if name.startswith('Data/') and '/StreamingAssets/' not in name and (p.suffix in {'.assets', '.resS', '.resource'} or p.name.startswith('level') or p.name in {'globalgamemanagers', 'global-metadata.dat', 'ScriptingAssemblies.json'}) or (name.startswith('Data/StreamingAssets/aa/') and (not name.endswith('.bundle'))) or (name.endswith('.bundle') and ('font' in p.name.lower() or 'material' in p.name.lower())):
            dest = (asset_root / name).resolve()
            if not dest.is_relative_to(asset_root.resolve()):
                raise ValueError('Invalid source path')
            record_file(dest, effective.read(offset, size), hashes, name)
    exi, = [i for i, fs in enumerate(update.fsh) if fs[2] == 1 and fs[3] == 2]
    exfs = update.fsh[exi]
    offset, size = struct.unpack_from('<QQ', exfs, 64)
    ex = PlainSection(update, exi).read(offset, size)
    assert ex[:4] == b'PFS0'
    count, length = struct.unpack_from('<II', ex, 4)
    names = ex[16 + count * 24:16 + count * 24 + length]
    data_start = 16 + count * 24 + length
    for i in range(count):
        offset, size, start, _ = struct.unpack_from('<QQII', ex, 16 + i * 24)
        name = names[start:names.index(b'\x00', start)].decode('utf-8')
        if name == 'main':
            main = ex[data_start + offset:data_start + offset + size]
            assert main.startswith(b'NSO0')
            record_file(ROOT / 'source_cache/main_v102', main, hashes, 'exefs/main')
    report = dict(base=base_meta, update=update_meta, build_id=main[64:96].hex().upper(), base_files=len(pre), effective_files=len(files), relocations=len(reloc.relocs), added=sorted(set(lookup) - {x[0] for x in pre}), update_verified_data_blocks=len(effective.physical.checked), exported=hashes)
    for fname, data in (('source_inventory.json', report), ('effective_files.json', files)):
        (ROOT / fname).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Build ID', report['build_id'], '| extracted', len(hashes), flush=True)
if __name__ == '__main__':
    main()
