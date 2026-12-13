"""Read current NSP identities and authenticated effective resource dependencies."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
from datetime import datetime, timedelta, timezone
import contextlib
import hashlib
import io
import json
from pathlib import Path
import struct
import sys
ROOT = Path(__file__).resolve().parent.parent
SKILL = Path(_ptp_config.value('input_11b3ace986'))
sys.path.insert(0, str(SKILL))
import bktr_romfs as B
from nsp_plainromfs import parse_romfs
from _lib.hoshioji_romfs import PlainSection, Patch, Romfs, cnmt, check_program
from _lib.bezel_voltage import members, unpack
TITLE = 72270899529170944
SOURCE = Path(_ptp_config.value('input_0282e3679a'))

def sha(data):
    return hashlib.sha256(data).hexdigest()

def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert path.read_bytes() == data, path
    else:
        path.write_bytes(data)

def json_save(name, obj):
    path = ROOT / 'analysis' / name
    if path.exists():
        assert json.loads(path.read_text('utf-8')) == obj, path
    else:
        path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), 'utf-8')

def progress(text):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    with Path(_ptp_config.value('input_bbbd1dc544')).open('a', encoding='utf-8', newline='\n') as stream:
        stream.write(f'\n- {stamp} 今宵雅京牙沙門NS：{text}\n')
    print(text, flush=True)

def quiet(call, *args, **kwargs):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return call(*args, **kwargs)

def view_for(nca, base=None):
    sid, = [i for i, (start, end) in enumerate(nca.secs) if end > start and nca.fsh[i][3] == 3]
    fs = nca.fsh[sid]
    assert struct.unpack_from('<I', fs, 20)[0] == 7
    levels = [struct.unpack_from('<QQI', fs, 24 + i * 24) for i in range(6)]
    assert struct.unpack_from('<QQ', fs, 376) == (0, 0), 'Compressed section requires separate reader.'
    assert struct.unpack_from('<QQ', fs, 328) == (0, 0), 'Sparse section requires separate reader.'
    if fs[4] == 4:
        assert base is not None
        section = quiet(Patch, nca, sid, base)
        reader = section.vread
    else:

        class ProvenPlainSection(PlainSection):

            def __init__(self, obj, index, content_key):
                super().__init__(obj, index)
                self._content_key = content_key

            def read(self, offset, size):
                return self.nca._ctr(self._content_key, self.nca.sec_hi(self.index), self.nca.secs[self.index][0] + offset, size)
        candidates = []
        for key in set(nca.alt_keys + list(nca.keys_by_sec.values())):
            candidate = ProvenPlainSection(nca, sid, key)
            off0, size0, shift0 = levels[0]
            block_size = 1 << shift0
            block = candidate.read(off0, min(size0, block_size)).ljust(block_size, b'\x00')
            if hashlib.sha256(block).digest() == fs[200:232]:
                candidates.append(candidate)
        assert len(candidates) == 1, 'No uniquely authenticated plain-section content key.'
        section = candidates[0]
        reader = section.read
    view = Romfs(reader, levels, fs[200:232])
    files, _ = parse_romfs(view)
    assert len(files) == len({r[0] for r in files})
    return (section, view, files)

def exefs(nca, label):
    matches = []
    for sid, (start, end) in enumerate(nca.secs):
        if end <= start or nca.fsh[sid][2:4] != bytes((1, 2)):
            continue

        def reader(offset, size):
            if nca.fsh[sid][4] == 1:
                nca.f.seek(nca.off + start + offset)
                return nca.f.read(size)
            return PlainSection(nca, sid).read(offset, size)
        offset, size = struct.unpack_from('<QQ', nca.fsh[sid], 64)
        head = reader(offset, 16)
        assert head[:4] == b'PFS0'
        count, string_size = struct.unpack_from('<II', head, 4)
        assert count < 256 and 16 + count * 24 + string_size <= size
        table = reader(offset + 16, count * 24 + string_size)
        names = table[count * 24:]
        if b'main\x00' in names and b'main.npdm\x00' in names:
            matches.append((sid, start, offset, size, count, string_size, table, names))
    sid, start, offset, size, count, string_size, table, names = matches[0]
    assert len(matches) == 1, 'ExeFS must be distinguished from the separate logo PFS0.'
    section = PlainSection(nca, sid)
    data = offset + 16 + count * 24 + string_size
    result = []
    for i in range(count):
        off, length, noff, _ = struct.unpack_from('<QQII', table, i * 24)
        name = names[noff:names.index(0, noff)].decode('utf-8')
        assert '/' not in name and '\\' not in name and (data - offset + off + length <= size)
        if name not in {'main', 'main.npdm'}:
            continue
        raw = section.read(data + off, length)
        save(ROOT / 'original' / label / 'exefs' / name, raw)
        row = {'name': name, 'bytes': length, 'sha256': sha(raw)}
        if raw[:4] == b'NSO0':
            row['build_id'] = raw[64:96].hex().upper()
        result.append(row)
    return result

def main():
    keys = B.load_keys(_ptp_config.value('input_78c75a05b9'))
    packages = []
    opened = []
    try:
        for path in sorted(SOURCE.glob('*.nsp')):
            entries = B.pfs0_list(str(path))
            assert entries and len(entries) == len({e[0] for e in entries})
            assert all((0 <= off <= off + length <= path.stat().st_size for _, off, length in entries))
            meta_entry, = [e for e in entries if '.cnmt.' in e[0]]
            meta = quiet(cnmt, path, meta_entry[1], keys)
            assert meta['title_id'] in {TITLE, TITLE + 2048, TITLE + 4097, TITLE + 4098, TITLE + 4099}
            ticket, = [e for e in entries if e[0].endswith('.tik')]
            with path.open('rb') as stream:
                stream.seek(ticket[1])
                ticket_bytes = stream.read(ticket[2])
            ticket_path = ROOT / 'packages/tickets' / ticket[0]
            save(ticket_path, ticket_bytes)
            content = []
            omitted = []
            for record in meta['contents']:
                matches = [e for e in entries if e[0] == record['id'] + '.nca']
                if not matches and record['kind'] == 6:
                    omitted.append(record)
                    continue
                entry, = matches
                assert entry[2] == record['bytes']
                nca = quiet(B.Nca, str(path), keys, str(ticket_path), off=entry[1], size=entry[2])
                opened.append(nca)
                assert nca.nca_size == entry[2]
                with path.open('rb') as stream:
                    stream.seek(entry[1])
                    remaining = entry[2]
                    digest = hashlib.sha256()
                    while remaining:
                        chunk = stream.read(min(8 << 20, remaining))
                        assert chunk
                        digest.update(chunk)
                        remaining -= len(chunk)
                assert digest.hexdigest() == record['sha256'], 'Content NCA differs from CNMT.'
                content.append((record, nca))
            meta['omitted_delta_fragments'] = omitted
            packages.append((path, meta, content))
        summary = []
        for path, meta, content in packages:
            summary.append({'nsp': str(path), 'title_id': f"{meta['title_id']:016X}", 'version': meta['version'], 'cnmt_kind': meta['kind'], 'related_id': f"{meta['related_id']:016X}", 'contents': [{**r, 'nca_title_id': f'{n.title_id:016X}', 'content_type': n.hdr[517]} for r, n in content], 'all_present_runtime_content_cnmt_hashes': True, 'omitted_delta_fragments': meta['omitted_delta_fragments']})
        json_save('package_identity.json', summary)
        progress('5份NSP的CNMT、应用/追加身份及实际运行内容NCA摘要核对通过；传输用DeltaFragment缺项已单独记录，开始读取当前有效资源。')
        base, = [p for p in packages if p[1]['kind'] == 128]
        update, = [p for p in packages if p[1]['kind'] == 129]
        assert base[1]['title_id'] == TITLE and base[1]['version'] == 0
        assert update[1]['related_id'] == TITLE and update[1]['version'] == 262144
        bn, = [n for r, n in base[2] if r['kind'] == 1]
        un, = [n for r, n in update[2] if r['kind'] == 1]
        base_section, bv, bfiles = view_for(bn)
        update_section, uv, ufiles = view_for(un, base_section)
        base_lookup = {n: (off, size) for n, off, size in bfiles}
        exported, members_manifest = ([], [])
        for name, off, size in ufiles:
            filename = Path(name).name
            selected = name in {'boot.lua', 'assetsDirectoryPath', 'startInDirectoryPath'} or (name.startswith('Archive/') and (not filename.startswith('texture~')))
            if not selected:
                continue
            relative = Path(name)
            assert not relative.is_absolute() and '..' not in relative.parts
            raw = uv.read(off, size)
            old = bv.read(*base_lookup[name]) if name in base_lookup else None
            save(ROOT / 'original/effective/romfs' / relative, raw)
            if old is not None:
                save(ROOT / 'original/base/romfs' / relative, old)
            exported.append({'name': name, 'bytes': size, 'sha256': sha(raw), 'base_sha256': sha(old) if old is not None else None, 'changed': raw != old})
            if raw[:4] == b'SCNE':
                for member in members(raw):
                    logical = member[0]
                    blob = unpack(raw, member)
                    members_manifest.append({'archive': name, 'member': logical, 'bytes': len(blob), 'signature': blob[:16].hex(), 'sha256': sha(blob)})
                    if blob[:4] in {b'FFNT', b'BZLA'} or logical.endswith(('.bflyt', '.bfnt', '.bffnt', '.xml', '.csv')):
                        assert not Path(logical).is_absolute() and '..' not in Path(logical).parts
                        save(ROOT / 'original/effective/members' / filename / logical, blob)
        dlc_rows = []
        for path, meta, content in packages:
            if meta['kind'] != 130:
                continue
            dn, = [n for r, n in content if r['kind'] == 2]
            _, view, files = view_for(dn)
            saved = []
            for name, off, size in files:
                if not (name.startswith('Archive/script~') and name.endswith('.bea')):
                    continue
                raw = view.read(off, size)
                save(ROOT / 'original/dlc/romfs' / name, raw)
                saved.append({'name': name, 'bytes': size, 'sha256': sha(raw)})
            dlc_rows.append({'title_id': f"{meta['title_id']:016X}", 'romfs_files': len(files), 'scripts': saved, 'verified_data_blocks': len(view.checked)})
        display_versions = []
        for label, package in [('base', base), ('update', update)]:
            control, = [n for r, n in package[2] if r['kind'] == 3]
            _, view, files = view_for(control)
            nacp, = [(off, size) for name, off, size in files if name == 'control.nacp']
            raw = view.read(*nacp)
            save(ROOT / 'original' / label / 'control.nacp', raw)
            display_versions.append({'label': label, 'display_version': raw[12384:12400].split(b'\x00')[0].decode('ascii')})
        result = {'title_id': f'{TITLE:016X}', 'base_files': len(bfiles), 'effective_files': len(ufiles), 'display_versions': display_versions, 'all_effective_files': ufiles, 'selected': exported, 'member_inventory': members_manifest, 'dlc': dlc_rows, 'base_verified_data_blocks': len(bv.checked), 'effective_verified_data_blocks': len(uv.checked), 'base_exefs': exefs(bn, 'base'), 'effective_exefs': exefs(un, 'effective'), 'runtime_tested': False, 'font_preview_approved': False, 'patch_produced': False}
        json_save('resource_inventory.json', result)
        progress(f'当前有效版本和资源已读取：本体{len(bfiles)}文件、更新视图{len(ufiles)}文件，选取{len(exported)}个文本/字库/界面依赖；三DLC脚本已核对。只读原始资源，尚未制作补丁。')
        print(json.dumps({'versions': display_versions, 'selected': len(exported), 'fonts': [r for r in members_manifest if r['signature'].startswith('46464e54')], 'changed': [r['name'] for r in exported if r['changed']]}, ensure_ascii=False, indent=2))
    finally:
        for nca in opened:
            nca.f.close()
if __name__ == '__main__':
    main()
