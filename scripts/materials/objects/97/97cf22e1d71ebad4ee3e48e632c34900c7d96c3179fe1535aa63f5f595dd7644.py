"""Verify current XCI/CNMT and selectively extract font/scenario/native inputs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_a131aa2870 as _ptp_config
import io
import struct
import sys
import zipfile
import zlib
from project import *
sys.path.insert(0, str(EXTRACTION))
import bktr_romfs as B
from _lib.hoshioji_romfs import Romfs, cnmt, check_program
from _lib.gss_lsdarc import read_index, unpack_entry
from nsp_plainromfs import parse_romfs

def secure_entries(path):
    """Follow this XCI's HEAD/root HFS0; do not scan a firmware partition."""
    with Path(path).open('rb') as f:
        header = f.read(512)
        assert header[256:260] == b'HEAD'
        root, header_size = struct.unpack_from('<QQ', header, 304)
        f.seek(root)
        assert hashlib.sha256(f.read(header_size)).digest() == header[320:352]

        def table(at, bound):
            f.seek(at)
            head = f.read(16)
            assert head[:4] == b'HFS0'
            count, names_size = struct.unpack_from('<II', head, 4)
            assert count <= 4096 and names_size <= 1 << 20
            data = f.read(count * 64 + names_size)
            names = data[count * 64:]
            base = at + 16 + len(data)
            result = []
            for i in range(count):
                off, size, no, hashed, hashed_off = struct.unpack_from('<QQIIQ', data, i * 64)
                assert base + off + size <= bound and hashed_off + hashed <= size
                name = names[no:names.index(0, no)].decode('utf-8')
                f.seek(base + off + hashed_off)
                assert hashlib.sha256(f.read(hashed)).digest() == data[i * 64 + 32:i * 64 + 64]
                result.append((name, base + off, size))
            return result
        roots = table(root, Path(path).stat().st_size)
        _, at, size = next((r for r in roots if r[0] == 'secure'))
        return table(at, at + size)

def main_nso(nca):
    for sid, (start, end) in enumerate(nca.secs):
        fs = nca.fsh[sid]
        if end <= start or fs[8:12] == b'IVFC':
            continue
        block_size, count = struct.unpack_from('<II', fs, 40)
        if not (0 < block_size < 1 << 28 and 2 <= count <= 4):
            continue
        regions = [struct.unpack_from('<QQ', fs, 48 + i * 16) for i in range(count)]
        ho, hn = regions[0]
        do, dn = regions[-1]
        for key in set(nca.alt_keys + list(nca.keys_by_sec.values())):
            reader = B.SecReader(nca, sid, key=key)
            if reader.read(do, 4) != b'PFS0':
                continue
            table, data = (reader.read(ho, hn), reader.read(do, dn))
            assert digest(table) == fs[8:40].hex()
            for i, at in enumerate(range(0, dn, block_size)):
                assert hashlib.sha256(data[at:at + block_size]).digest() == table[i * 32:(i + 1) * 32]
            num, sl = struct.unpack_from('<II', data, 4)
            ns, ds = (16 + 24 * num, 16 + 24 * num + sl)
            for i in range(num):
                off, size, no, _ = struct.unpack_from('<QQII', data, 16 + 24 * i)
                name = data[ns + no:data.index(0, ns + no)].decode()
                if name == 'main':
                    return data[ds + off:ds + off + size]
    raise ValueError('No verified main NSO')

def decode_nso(raw):
    assert raw[:4] == b'NSO0'
    flags = struct.unpack_from('<I', raw, 12)[0]
    segments, extent = ([], 0)
    for i in range(3):
        offset, memory, size = struct.unpack_from('<III', raw, 16 + 16 * i)
        packed = struct.unpack_from('<I', raw, 96 + 4 * i)[0] if flags & 1 << i else size
        blob = raw[offset:offset + packed]
        assert len(blob) == packed
        if flags & 1 << i:
            if blob[:4] == b'ZBIC':
                blob = zlib.decompress(blob[4:])
                codec = 'ZBIC/zlib'
            else:
                import lz4.block
                blob = lz4.block.decompress(blob, uncompressed_size=size)
                codec = 'LZ4'
        else:
            codec = 'plain'
        assert len(blob) == size
        if flags & 1 << i + 3:
            assert hashlib.sha256(blob).digest() == raw[160 + i * 32:192 + i * 32]
        segments.append({'index': i, 'memory': memory, 'bytes': size, 'codec': codec, 'sha256': digest(blob), 'data': blob})
        extent = max(extent, memory + size)
    output = bytearray(extent)
    for seg in segments:
        output[seg['memory']:seg['memory'] + seg['bytes']] = seg.pop('data')
    return (bytes(output), segments)

def extract_zip(path, folder):
    records = []
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        for item in z.infolist():
            if item.is_dir():
                continue
            parts = Path(item.filename)
            assert not parts.is_absolute() and '..' not in parts.parts
            raw = z.read(item, pwd=__import__('os').environ.get('PRETRANS_ARCHIVE_PASSWORD', '').encode('utf-8') or None)
            target = folder / parts
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            records.append({'path': item.filename, 'bytes': len(raw), 'sha256': digest(raw)})
    return records

def main():
    assert not (WORK / 'intake.json').exists()
    progress('开始新一轮原版、现有v1.0.0补丁与译库校验；先制作实际字库十字预览，确认前不制作新补丁。')
    record = {}
    for label, path in [('source', SOURCE), ('baseline', BASELINE), ('database', DATABASE)]:
        record[label] = {'path': str(path), 'bytes': path.stat().st_size, 'sha256': file_sha(path)}
    record['baseline_members'] = extract_zip(BASELINE, WORK / 'baseline')
    record['database_members'] = extract_zip(DATABASE, WORK / 'database')
    keys = B.load_keys(str(ROOT / _ptp_config.value('credentials_b63878ff71')))
    entries = secure_entries(SOURCE)
    metadata = []
    for name, off, size in entries:
        if '.cnmt.' not in name:
            continue
        try:
            item = cnmt(SOURCE, off, keys)
        except Exception:
            continue
        if item['title_id'] == int(TITLE, 16):
            metadata.append((off, item))
    assert len(metadata) == 1, [(hex(off), r['title_id']) for off, r in metadata]
    application = metadata[0][1]
    assert application['kind'] == 128
    record['cnmt'] = application
    program, = [r for r in application['contents'] if r['kind'] == 1]
    sources = [(off, size) for name, off, size in entries if name == program['id'] + '.nca']
    nca = None
    for off, size in sources:
        try:
            candidate = B.Nca(str(SOURCE), keys, off=off, size=size)
        except Exception:
            continue
        if candidate.title_id == int(TITLE, 16) and candidate.nca_size == program['bytes']:
            nca = candidate
            break
        candidate.f.close()
    assert nca is not None
    try:
        record['program_validation'] = check_program(nca, program)
        assert record['program_validation']['cnmt_match']
        progress('当前XCI程序内容与CNMT哈希一致；开始按需提取脚本、三款字体图集和原生显示资源。')
        sid, = [i for i, fs in enumerate(nca.fsh) if fs[8:12] == b'IVFC']
        fs = nca.fsh[sid]
        levels = [struct.unpack_from('<QQI', fs, 24 + i * 24) for i in range(6)]
        native = B.pick_romfs_reader(nca, sid)
        reader = Romfs(native.read, levels, fs[200:232])
        files, _ = parse_romfs(reader)
        save(WORK / 'romfs_inventory.json', [{'path': name, 'offset': off, 'bytes': size} for name, off, size in files])
        selected = {'SCRDATA.BIN', 'SCRDATA.ARC', 'FONTDATA.BIN', 'FONTDATA.ARC'}
        exported = []
        for name, off, size in files:
            if name not in selected:
                continue
            raw = reader.read(off, size)
            target = WORK / 'original/romfs' / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            exported.append({'path': name, 'bytes': size, 'sha256': digest(raw)})
        assert len(exported) == 4
        record['resources'] = exported
        main = main_nso(nca)
    finally:
        nca.f.close()
    flat, seg = decode_nso(main)
    out = WORK / 'original/exefs/main'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(main)
    (WORK / 'original/main.flat').write_bytes(flat)
    record['main'] = {'sha256': digest(main), 'bytes': len(main), 'build_id': main[64:96].hex(), 'flat_sha256': digest(flat), 'segments': seg}
    font_records = []
    for kind, folder in [('original', WORK / 'original/romfs'), ('baseline', WORK / 'baseline/atmosphere/contents' / TITLE.lower() / 'romfs')]:
        if not folder.exists() and kind == 'baseline':
            matches = list((WORK / 'baseline/atmosphere/contents').glob('*/romfs'))
            assert len(matches) == 1
            folder = matches[0]
        for base in ('FONTDATA', 'SCRDATA'):
            idx, used = read_index(folder / (base + '.BIN'))
            arc = (folder / (base + '.ARC')).read_bytes()
            assert len({e['name'] for e in idx}) == len(idx)
            target = WORK / kind / ('fonts' if base == 'FONTDATA' else 'scripts')
            target.mkdir(parents=True, exist_ok=True)
            for e in idx:
                assert e['off'] + e['sz'] <= len(arc)
                raw = unpack_entry(arc, e)
                assert len(raw) == e['usz']
                (target / (e['name'] + '.bin')).write_bytes(raw)
                if base == 'FONTDATA':
                    font_records.append({'kind': kind, 'name': e['name'], 'bytes': len(raw), 'sha256': digest(raw), 'signature': raw[:12].hex(), 'packed': e['isp']})
    record['fonts'] = font_records
    record['runtime_tested'] = False
    save(WORK / 'intake.json', record)
    save(REPORT / '输入与资源校验.json', record)
    progress(f"原版与当前补丁字体/脚本已按需提取并校验；Title ID {TITLE}，Build ID {record['main']['build_id']}。")
    print('FONT_RESOURCES', [(r['kind'], r['name'], r['bytes']) for r in font_records])
if __name__ == '__main__':
    main()
