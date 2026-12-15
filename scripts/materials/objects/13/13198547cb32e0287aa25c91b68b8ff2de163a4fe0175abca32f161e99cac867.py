"""Verify NSP identity; extract selected resources and freeze existing patch."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from collections import Counter
import struct
import sys
import zipfile
from project import *
EXTRACT = Path(_ptp_config.value('input_d94c5c80b6'))
sys.path.insert(0, str(EXTRACT))
import bktr_romfs as B
from _lib.hoshioji_romfs import Romfs, cnmt, check_program
from nsp_plainromfs import parse_romfs
from UnityPy import load as unity_load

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
            table = reader.read(ho, hn)
            assert hashlib.sha256(table).digest() == fs[8:40]
            data = reader.read(do, dn)
            for i, at in enumerate(range(0, dn, block_size)):
                assert hashlib.sha256(data[at:at + block_size]).digest() == table[i * 32:(i + 1) * 32]
            num, sl = struct.unpack_from('<II', data, 4)
            ns = 16 + 24 * num
            ds = ns + sl
            for i in range(num):
                off, size, no, _ = struct.unpack_from('<QQII', data, 16 + 24 * i)
                name = data[ns + no:data.index(0, ns + no)].decode()
                if name == 'main':
                    return data[ds + off:ds + off + size]
    raise ValueError('No verified main NSO')

def main():
    assert not (WORK / 'intake.json').exists()
    progress('开始新一轮补译/字体/排版核验；保持原NSP、译库与现有v1.0.0补丁只读，字体预览确认前不制作成品补丁。')
    record = {'source': {'path': str(SOURCE), 'sha256': file_sha(SOURCE), 'bytes': SOURCE.stat().st_size}, 'baseline': {'path': str(BASELINE), 'sha256': file_sha(BASELINE), 'bytes': BASELINE.stat().st_size}, 'database': {'path': str(DATABASE), 'sha256': file_sha(DATABASE), 'bytes': DATABASE.stat().st_size}}
    for src, dest in [(BASELINE, WORK / 'baseline'), (DATABASE, WORK / 'database')]:
        with zipfile.ZipFile(src) as z:
            assert z.testzip() is None
            entries = []
            for info in z.infolist():
                path = Path(info.filename)
                assert not path.is_absolute() and '..' not in path.parts
                if info.is_dir():
                    continue
                blob = z.read(info, pwd=__import__('os').environ.get('PRETRANS_ARCHIVE_PASSWORD', '').encode('utf-8') or None)
                target = dest / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(blob)
                entries.append({'name': info.filename, 'bytes': len(blob), 'sha256': digest(blob)})
            record[dest.name + '_members'] = entries
    files = B.pfs0_list(str(SOURCE))
    index = {name: (off, size) for name, off, size in files}
    keys = B.load_keys(str(ROOT / _ptp_config.value('credentials_fb834a9dc6')))
    meta_name, = [n for n in index if n.endswith('.cnmt.nca')]
    info = cnmt(SOURCE, index[meta_name][0], keys)
    assert info['title_id'] == int(TITLE, 16) and info['kind'] == 128
    selected, = [r for r in info['contents'] if r['kind'] == 1]
    nca_name = selected['id'] + '.nca'
    off, size = index[nca_name]
    ticket_name, = [n for n in index if n.endswith('.tik')]
    to, ts = index[ticket_name]
    with SOURCE.open('rb') as f:
        f.seek(to)
        ticket = f.read(ts)
    ticket_path = WORK / 'private/source.tik'
    ticket_path.parent.mkdir(parents=True, exist_ok=True)
    ticket_path.write_bytes(ticket)
    nca = B.Nca(str(SOURCE), keys, str(ticket_path), off=off, size=size)
    try:
        validation = check_program(nca, selected)
        assert validation['cnmt_match']
        sid, = [i for i, fs in enumerate(nca.fsh) if fs[8:12] == b'IVFC']
        fs = nca.fsh[sid]
        levels = [struct.unpack_from('<QQI', fs, 24 + i * 24) for i in range(6)]
        reader = B.pick_romfs_reader(nca, sid)
        romfs = Romfs(reader.read, levels, fs[200:232])
        listing, _ = parse_romfs(romfs)
        save(WORK / 'romfs_inventory.json', [{'path': n, 'offset': o, 'bytes': s} for n, o, s in listing])
        chosen = []
        for name, off, size in listing:
            if name in ('Data/data.unity3d', 'Data/Managed/Metadata/global-metadata.dat') or (name.startswith('Data/StreamingAssets/ab_switch/') and Path(name).name in ('data', 'script', 'ov')):
                blob = romfs.read(off, size)
                target = WORK / 'original' / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(blob)
                chosen.append({'path': name, 'bytes': size, 'sha256': digest(blob)})
                progress(f'原版资源校验并读取：{name}，{size:,}字节。')
        main = main_nso(nca)
        (WORK / 'original/main').write_bytes(main)
        import lz4.block
        flags = struct.unpack_from('<I', main, 12)[0]
        flat = bytearray()
        for i, at in enumerate((16, 32, 48)):
            start, addr, length = struct.unpack_from('<3I', main, at)
            packed_len = struct.unpack_from('<I', main, 96 + 4 * i)[0]
            segment = lz4.block.decompress(main[start:start + packed_len], uncompressed_size=length) if flags & 1 << i else main[start:start + length]
            assert len(segment) == length and len(flat) <= addr
            if flags & 8 << i:
                assert hashlib.sha256(segment).digest() == main[160 + 32 * i:192 + 32 * i]
            flat.extend(b'\x00' * (addr - len(flat)))
            flat.extend(segment)
        (WORK / 'original/main.flat').write_bytes(flat)
        record.update(cnmt=info, program_validation=validation, resources=chosen, main_sha256=digest(main), build_id=main[64:96].hex().upper())
    finally:
        nca.f.close()
    for label, root in [('original', WORK / 'original'), ('baseline', WORK / 'baseline' / 'atmosphere/contents' / TITLE / 'romfs')]:
        record[label + '_bundles'] = {}
        for rel in ['Data/data.unity3d', 'Data/StreamingAssets/ab_switch/script', 'Data/StreamingAssets/ab_switch/data']:
            path = root / rel
            if not path.exists():
                continue
            env = unity_load(str(path))
            record[label + '_bundles'][rel] = dict(Counter((o.type.name for o in env.objects)))
            if rel.endswith('/script'):
                for obj in env.objects:
                    if obj.type.name == 'TextAsset':
                        a = obj.read()
                        out = WORK / label / 'script_text' / (a.m_Name + '.txt')
                        out.parent.mkdir(parents=True, exist_ok=True)
                        content = a.m_Script.encode('utf-8', 'surrogateescape') if isinstance(a.m_Script, str) else bytes(a.m_Script)
                        out.write_bytes(content)
    record.update(runtime_tested=False, preview_approved=False, build_authorized_after_preview=False)
    save(WORK / 'intake.json', record)
    save(REPORT / '输入与结构初检.json', record)
    progress('原版输入、CNMT程序哈希、现有补丁和译库校验完成；开始检查实际字体图集、字号和显示控件。')
if __name__ == '__main__':
    main()
