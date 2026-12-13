"""Read accepted EXEs without executing their bundled programs."""
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import struct
import sys
import zipfile
import zlib
from PyInstaller.archive.readers import CArchiveReader
import pycdlib
from task_support import INPUT, REPORT, SKILL, WORK, save, stage
sys.path.insert(0, str(SKILL / 'assets/psp-iso-patcher-template'))
from iso_files import ISOImage

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def member_inventory(path):
    with ISOImage(path) as iso:
        return [{'path': name, 'size': entry['size'], 'sha256': iso.digest(name), 'spans': entry['spans']} for name, entry in sorted(iso.files.items())]

def recover_miyako(source, delta, manifest, output):
    assert sha(source) == manifest['source']['sha256']
    assert sha(delta) == manifest['delta']['sha256']
    with delta.open('rb') as patch, source.open('rb') as original, output.open('xb') as target:
        magic, capacity = struct.unpack('<16sQ', patch.read(24))
        assert magic.rstrip(b'\x00') == b'MIYAKO_DELTA_V1' and capacity == 65536
        header = json.loads(patch.read(capacity))
        assert header['source'] == manifest['source'] and header['target'] == manifest['target']
        body = hashlib.sha256()

        def take(count):
            data = patch.read(count)
            assert len(data) == count
            body.update(data)
            return data
        for _ in range(header['operations']):
            operation = take(1)
            if operation == b'C':
                offset, length = struct.unpack('<QQ', take(16))
                assert offset + length <= manifest['source']['size']
                original.seek(offset)
                while length:
                    block = original.read(min(length, 8 << 20))
                    assert block
                    target.write(block)
                    length -= len(block)
            elif operation == b'Z':
                size, compressed, digest = struct.unpack('<QQ32s', take(48))
                assert size <= 8 << 20 and compressed <= 16 << 20
                decoder = zlib.decompressobj()
                data = decoder.decompress(take(compressed), size + 1)
                assert len(data) == size and decoder.eof and (not decoder.unused_data) and (not decoder.unconsumed_tail)
                assert hashlib.sha256(data).digest() == digest
                target.write(data)
            else:
                raise ValueError('Unrecognized historical delta operation')
        assert not patch.read(1) and body.hexdigest() == header['body_sha256']
    assert output.stat().st_size == manifest['target']['size']
    assert sha(output) == manifest['target']['sha256']

def main():
    stage('从两份旧交付EXE独立读取载荷，并恢复已验收的目标资源；所有原盘和旧ZIP只读。')
    results = {}
    for key, selector, disc_id in (('chronostasia', 'クロノスタシア', 'ULJM06359'), ('miyako', 'あわゆき', 'ULJM06070')):
        package = next((p for p in INPUT.glob('*.zip') if selector in p.name))
        source = next((p for p in INPUT.glob('*.iso') if selector in p.name))
        root = WORK / key
        root.mkdir()
        package_files = root / 'old_package'
        package_files.mkdir()
        with zipfile.ZipFile(package) as archive:
            assert archive.testzip() is None
            names = set()
            for item in archive.infolist():
                relative = PurePosixPath(item.filename.replace('\\', '/'))
                assert not relative.is_absolute() and '..' not in relative.parts and (item.filename not in names)
                names.add(item.filename)
                if item.is_dir():
                    continue
                target = package_files.joinpath(*relative.parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open('xb') as stream:
                    stream.write(archive.read(item))
        exe = next(package_files.rglob('*.exe'))
        expected_exe = {'chronostasia': 'bffaa666dce249a5ccefa255871a789f2972434ce0206e99009c3ca83d76b376', 'miyako': 'e32f89b9348880ccf1880f30b597a41fc64fa12491ac6f53c202169f0f24c909'}[key]
        assert sha(exe) == expected_exe
        reader = CArchiveReader(str(exe))
        embedded = {}
        for name in reader.toc:
            normalized = name.replace('\\', '/')
            if normalized.endswith(('miyako.delta', 'release_manifest.json')) or '/patch/' in '/' + normalized:
                relative = PurePosixPath(normalized)
                assert not relative.is_absolute() and '..' not in relative.parts
                data = reader.extract(name)
                target = root / 'embedded' / Path(*relative.parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open('xb') as stream:
                    stream.write(data)
                embedded[name] = {'path': str(target), 'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
        original = member_inventory(source)
        replacements = root / 'replacements'
        replacements.mkdir()
        if key == 'miyako':
            delta = next((root / 'embedded').rglob('miyako.delta'))
            manifest_path = next((root / 'embedded').rglob('release_manifest.json'))
            manifest = json.loads(manifest_path.read_text('utf-8-sig'))
            restored = root / 'historical_target.iso'
            recover_miyako(source, delta, manifest, restored)
            target_inventory = member_inventory(restored)
            old_by_name = {i['path']: i for i in original}
            assert set(old_by_name) == {i['path'] for i in target_inventory}
            with ISOImage(restored) as iso:
                for item in target_inventory:
                    if item['sha256'] == old_by_name[item['path']]['sha256']:
                        continue
                    target = replacements / item['path'].lstrip('/')
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with target.open('xb') as stream:
                        for physical, length in iso.slices(item['path']):
                            iso.stream.seek(physical)
                            while length:
                                data = iso.stream.read(min(length, 8 << 20))
                                assert data
                                stream.write(data)
                                length -= len(data)
            recovery_identity = {'path': str(restored), 'sha256': sha(restored)}
        else:
            target_inventory = []
            for item in original:
                target_info = dict(item)
                payload = [v for name, v in embedded.items() if name.replace('\\', '/').upper().endswith(item['path'])]
                if payload:
                    assert len(payload) == 1
                    data = Path(payload[0]['path']).read_bytes()
                    assert len(data) <= item['size']
                    with ISOImage(source) as iso:
                        data += iso.read(item['path'], len(data), item['size'] - len(data))
                    target = replacements / item['path'].lstrip('/')
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with target.open('xb') as stream:
                        stream.write(data)
                    target_info['sha256'] = hashlib.sha256(data).hexdigest()
                target_inventory.append(target_info)
            assert sum((a['sha256'] != b['sha256'] for a, b in zip(original, target_inventory))) == 3
            recovery_identity = {'prefix_resources_verified_against_accepted_exe': True, 'original_record_lengths_and_tails_preserved': True}
        changed = [{'path': a['path'], 'source_size': a['size'], 'target_size': b['size'], 'source_sha256': a['sha256'], 'target_sha256': b['sha256']} for a, b in zip(sorted(original, key=lambda x: x['path']), sorted(target_inventory, key=lambda x: x['path'])) if a['sha256'] != b['sha256']]
        result = {'key': key, 'disc_id': disc_id, 'source': str(source), 'source_iso_sha256_audit_only': sha(source), 'old_zip': str(package), 'old_zip_sha256': sha(package), 'old_exe_sha256': expected_exe, 'embedded': embedded, 'original_files': original, 'target_files': target_inventory, 'changed_files': changed, 'recovery': recovery_identity, 'replacements': str(replacements), 'runtime_tested': False}
        save(REPORT / f'{key}_基线与载荷.json', result)
        results[key] = result
        stage(f'{key}已从现存旧EXE恢复并校验：{len(original)}个内部文件，{len(changed)}个变更资源；原包和原盘保持。')
        print(json.dumps({'title': key, 'files': len(original), 'changed': changed}, ensure_ascii=False, indent=2), flush=True)
    save(REPORT / '基线汇总.json', results)
if __name__ == '__main__':
    main()
