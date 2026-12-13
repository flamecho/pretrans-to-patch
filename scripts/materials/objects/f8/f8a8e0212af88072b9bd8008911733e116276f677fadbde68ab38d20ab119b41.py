"""Verify sideA XCI/update identity and export the effective original resources."""
import _ptp_source_config_dd3699d310 as _ptp_config
import hashlib
import json
import struct
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent
SKILL = Path(_ptp_config.value('input_eb8c45b6ca'))
sys.path[:0] = [str(SKILL / 'vn-custom-bytecode-text/scripts'), str(SKILL / 'pretrans-to-patch/dependencies/python/cp313-win_amd64')]
import bktr_romfs as B
from _lib.hoshioji_romfs import PlainSection, Romfs, cnmt, check_program
from _lib.stc_romfs import Compressed, CompressedPatch, open_program
from nsp_plainromfs import parse_romfs
SOURCE = Path(_ptp_config.value('input_d9e4fd6f8f'))
TARGET = 72159780487077888

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def level_view(reader, fs):
    levels = [struct.unpack_from('<QQI', fs, 24 + i * 24) for i in range(6)]
    physical = Romfs(reader, levels, fs[200:232])
    _, table_size = struct.unpack_from('<QQ', fs, 376)
    return Compressed(physical, fs) if table_size else physical

def xci_secure_entries(path):
    """Follow the root's secure entry; the system update HFS0 is not the game."""
    from crazychain_xci import read_hfs0, names_of
    with path.open('rb') as stream:
        header = stream.read(512)
        assert header[256:260] == b'HEAD'
        root_offset, root_size = struct.unpack_from('<QQ', header, 304)
        entries, names, start = read_hfs0(stream, root_offset)
        labels = names_of(entries, names)
        index = labels.index('secure')
        relative, size, _, hashed_size, digest = entries[index]
        secure_offset = start + relative
        stream.seek(secure_offset)
        assert hashlib.sha256(stream.read(hashed_size)).digest() == digest
        entries, names, start = read_hfs0(stream, secure_offset)
        labels = names_of(entries, names)
        out = []
        for name, (relative, length, _, hashed_size, digest) in zip(labels, entries):
            absolute = start + relative
            assert secure_offset <= absolute and absolute + length <= secure_offset + size
            stream.seek(absolute)
            assert hashlib.sha256(stream.read(hashed_size)).digest() == digest, name
            if name.endswith('.nca'):
                out.append((length, name, absolute))
    return out

def open_base(keys):
    path, = SOURCE.glob('*.xci')
    entries = xci_secure_entries(path)
    valid = {}
    for size, name, off in entries:
        if '.cnmt.' not in name:
            continue
        try:
            meta = cnmt(path, off, keys)
        except (Exception, SystemExit):
            continue
        if meta['title_id'] == TARGET and meta['kind'] == 128:
            valid[off] = meta
    assert len(valid) == 1, ('base CNMT candidates', list(valid))
    meta_offset, = valid
    meta = valid[meta_offset]
    record, = [x for x in meta['contents'] if x['kind'] == 1]
    candidates = [e for e in entries if e[1] == record['id'] + '.nca']
    found = []
    for size, name, off in candidates:
        try:
            nca = B.Nca(str(path), keys, off=off, size=size)
        except (Exception, SystemExit):
            continue
        if nca.title_id == TARGET and nca.hdr[517] == 0:
            found.append(nca)
        else:
            nca.f.close()
    assert len(found) == 1, ('base programs', len(found))
    nca, = found
    meta['program_hash'] = check_program(nca, record)
    assert meta['program_hash']['cnmt_match']
    index, = [i for i, fs in enumerate(nca.fsh) if fs[3] == 3]
    keys_to_try = list(dict.fromkeys([nca.keys_by_sec.get(index), *nca.alt_keys]))
    verified = []
    for key in keys_to_try:
        if key is None:
            continue
        nca.keys_by_sec[index] = key
        section = PlainSection(nca, index)
        try:
            view = level_view(section.read, nca.fsh[index])
            assert struct.unpack('<Q', view.read(0, 8))[0] == 80
            parse_romfs(view)
            verified.append((key, section, view))
        except (Exception, SystemExit):
            continue
    assert len(verified) == 1, ('base verified sections', len(verified))
    key, section, view = verified[0]
    nca.keys_by_sec[index] = key
    meta['container'] = str(path)
    return (nca, meta, index, section, view)

def open_effective():
    keys = B.load_keys(_ptp_config.value('input_18b1007508'))
    base, base_meta, bi, bs, original = open_base(keys)
    path, = SOURCE.glob('*.nsp')
    cache = ROOT / 'source_cache'
    cache.mkdir(exist_ok=True)
    update, update_meta = open_program(path, cache, keys, 'update')
    assert base_meta['version'] == 0 and update_meta['version'] == 65536
    assert update_meta['kind'] == 129 and update_meta['related_id'] == TARGET
    assert update_meta['title_id'] == base_meta['related_id'] == TARGET + 2048
    assert update.title_id == base.title_id == TARGET
    assert update_meta['program_hash']['cnmt_match']
    ui, = [i for i, fs in enumerate(update.fsh) if fs[3] == 3 and fs[4] == 4]
    original_key = update.keys_by_sec.get(ui)
    candidates = list(dict.fromkeys([original_key, *update.alt_keys]))
    errors = []
    for key in candidates:
        if key is None:
            continue
        update.keys_by_sec[ui] = key
        try:
            reloc = CompressedPatch(update, ui, bs)
            effective = level_view(reloc.vread, update.fsh[ui])
            assert struct.unpack('<Q', effective.read(0, 8))[0] == 80
            parse_romfs(effective)
            break
        except (Exception, SystemExit) as exc:
            errors.append(type(exc).__name__ + ': ' + str(exc))
    else:
        raise ValueError(('effective update section failed', errors))
    update_meta['container'] = str(path)
    return (original, effective, base, update, base_meta, update_meta, reloc)

def record_file(path, raw, manifest, name):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert path.read_bytes() == raw, ('existing extract differs', str(path))
    else:
        with path.open('xb') as stream:
            stream.write(raw)
    manifest[name] = dict(bytes=len(raw), sha256=sha(raw))

def export_main(nca, path, hashes):
    index, = [i for i, fs in enumerate(nca.fsh) if fs[2] == 1 and fs[3] == 2]
    offset, size = struct.unpack_from('<QQ', nca.fsh[index], 64)
    raw = None
    for key in dict.fromkeys([nca.keys_by_sec.get(index), *nca.alt_keys]):
        if key is None:
            continue
        nca.keys_by_sec[index] = key
        candidate = PlainSection(nca, index).read(offset, size)
        if candidate[:4] == b'PFS0':
            raw = candidate
            break
    assert raw is not None, 'No valid ExeFS section'
    count, length = struct.unpack_from('<II', raw, 4)
    names = raw[16 + count * 24:16 + count * 24 + length]
    start = 16 + count * 24 + length
    for i in range(count):
        off, n, pos, _ = struct.unpack_from('<QQII', raw, 16 + i * 24)
        name = names[pos:names.index(b'\x00', pos)].decode('utf8')
        if name == 'main':
            main = raw[start + off:start + off + n]
            assert main[:4] == b'NSO0'
            record_file(path, main, hashes, 'exefs/main')
            return main[64:96].hex().upper()
    raise ValueError('Missing main')

def main():
    original, effective, base, update, base_meta, update_meta, reloc = open_effective()
    before, _ = parse_romfs(original)
    files, _ = parse_romfs(effective)
    assert len({x[0] for x in files}) == len(files)
    print('CNMT verified; base', len(before), 'effective', len(files), flush=True)
    output = ROOT / 'romfs_v101'
    hashes = {}
    for name, offset, size in files:
        p = Path(name)
        if name.startswith('Data/') and ('/StreamingAssets/' not in name or not name.endswith('.bundle')):
            dest = (output / name).resolve()
            assert dest.is_relative_to(output.resolve())
            record_file(dest, effective.read(offset, size), hashes, name)
            print('Extracted', name, size, flush=True)
    build_id = export_main(update, ROOT / 'source_cache/main_v101', hashes)
    physical = effective.physical if isinstance(effective, Compressed) else effective
    report = dict(base=base_meta, update=update_meta, build_id=build_id, base_files=len(before), effective_files=len(files), relocations=len(reloc.relocs), subsections=len(reloc.subs), added=sorted({x[0] for x in files} - {x[0] for x in before}), update_verified_data_blocks=len(physical.checked), exported=hashes)
    for fname, data in (('source_inventory.json', report), ('effective_files.json', files)):
        (ROOT / fname).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    base.f.close()
    update.f.close()
    print('Build ID', build_id, 'exported', len(hashes), flush=True)
if __name__ == '__main__':
    main()
