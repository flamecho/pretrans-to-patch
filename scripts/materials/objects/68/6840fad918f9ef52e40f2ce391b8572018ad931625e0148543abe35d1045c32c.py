"""Create isolated, byte-identical game files in different ISO layouts."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_6ea5c80753 as _ptp_config
from contextlib import ExitStack
from pathlib import Path
import hashlib
import json
import shutil
import struct
import time
import pycdlib
from intake import WORK, REPORT, SOURCE, record
from iso_files import ISOImage, canonical
FIX = WORK / 'build/fixtures'

class HashSink:

    def __init__(self):
        self.hash = hashlib.sha256()
        self.size = 0

    def write(self, data):
        self.hash.update(data)
        self.size += len(data)
        return len(data)

def independent_inventory(path):
    iso = pycdlib.PyCdlib()
    iso.open(str(path))
    result = {}
    try:
        for directory, _, files in iso.walk(iso_path='/'):
            for name in files:
                actual = directory.rstrip('/') + '/' + name
                sink = HashSink()
                iso.get_file_from_iso_fp(sink, iso_path=actual)
                result[canonical(actual)] = {'size': sink.size, 'sha256': sink.hash.hexdigest(), 'first_lba': iso.get_record(iso_path=actual).extent_location()}
    finally:
        iso.close()
    return result

def main():
    FIX.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((WORK / 'build/release_inputs/manifest.json').read_text('utf-8'))
    expected = {r['path']: r for r in manifest['files']}
    repacked = FIX / 'repacked_reordered.iso'
    if not repacked.exists():
        build_repacked(repacked)
    record('v0.1.2重排测试ISO已就绪，开始接续检查时间戳/填充变化与跨分段输入；既有测试输入不覆盖。')
    metadata = FIX / 'metadata_padding_changed.iso'
    if not metadata.exists():
        build_metadata(metadata)
    multi = FIX / 'repacked_multiextent_relocated_v2.iso'
    if not multi.exists():
        build_multi(repacked, multi)
    cases = []
    reference = independent_inventory(SOURCE)
    for label, path in [('canonical', SOURCE), ('repacked', repacked), ('metadata_padding', metadata), ('multiextent', multi)]:
        values = reference if label == 'canonical' else independent_inventory(path)
        assert set(values) == set(expected)
        for name, r in values.items():
            assert r['size'] == expected[name]['size'] and r['sha256'] == expected[name]['source_sha256'], (label, name)
        with ISOImage(path) as own:
            for name, r in values.items():
                assert own.digest(name) == r['sha256'] and own.files[name]['size'] == r['size']
            spans = own.files['/PSP_GAME/USRDIR/IMAGE.BIN']['spans']
        cases.append({'label': label, 'path': str(path), 'iso_size': path.stat().st_size, 'changed_first_lbas': sum((r['first_lba'] != reference[n]['first_lba'] for n, r in values.items())), 'independent_files_identical': True, 'image_spans': spans})
        print('FIXTURE_VERIFIED', label, cases[-1]['iso_size'], flush=True)
    assert cases[1]['changed_first_lbas'] > 0 and len(cases[-1]['image_spans']) == 2
    result = {'status': 'PASS', 'cases': cases, 'independent_reader': 'pycdlib 1.22.0 streaming extraction and SHA256', 'runtime_tested': False}
    (REPORT / '多布局测试输入核验.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
    record(_ptp_config.value('text_data_a4f2141798'))

def build_repacked(repacked):
    with ExitStack() as stack:
        original = pycdlib.PyCdlib()
        original.open(str(SOURCE))
        stack.callback(original.close)
        new = pycdlib.PyCdlib()
        new.new(interchange_level=4, sys_ident='PSP GAME', vol_ident='SRXFD_DIFFERENT_LAYOUT')
        stack.callback(new.close)
        with ISOImage(SOURCE) as source:
            paths = [r['actual_path'] for r in source.files.values()]
            directories = {str(Path(p).parent).replace('\\', '/') for p in paths}
            directories |= {str(Path(p).parent).replace('\\', '/') for p in list(directories)}
            directories.discard('/')
            directories.discard('.')
            for directory in sorted(directories, key=lambda p: (p.count('/'), p)):
                new.add_directory(iso_path=directory)
            for actual in sorted(paths, reverse=True):
                handle = stack.enter_context(original.open_file_from_iso(iso_path=actual))
                new.add_fp(handle, source.files[canonical(actual)]['size'], iso_path=actual + ';1')
        new.write(str(repacked))
    with repacked.open('ab') as stream:
        stream.write(b'NON_GAME_PADDING_v012\r\n' * 211 + b'END')

def build_metadata(metadata):
    shutil.copyfile(SOURCE, metadata)
    with ISOImage(SOURCE) as source:
        occupied = sorted(source.metadata + [(s['physical'], s['physical'] + s['size']) for r in source.files.values() for s in r['spans']])
        end, gap = (0, None)
        for start, stop in occupied:
            if start - end >= 512 and end >= 65536:
                gap = end + 16
                break
            end = max(end, stop)
        assert gap is not None
    with metadata.open('r+b') as stream:
        stream.seek(16 * 2048 + 813)
        stream.write(b'2026120623595900\x00')
        stream.seek(gap)
        stream.write(b'PADDING_IS_NOT_A_GAME_FILE' * 10)
        stream.seek(0, 2)
        stream.write(b'ALTERNATE_TRAILING_PADDING' * 123)

def build_multi(repacked, multi):
    shutil.copyfile(repacked, multi)
    with ISOImage(repacked) as image:
        logical = image.files['/PSP_GAME/USRDIR/IMAGE.BIN']
        assert len(logical['spans']) == 1
        source_start = logical['spans'][0]['physical']
        image_length = logical['size']
        actual = logical['actual_path']
    inspector = pycdlib.PyCdlib()
    inspector.open(str(repacked))
    parent = inspector.get_record(iso_path=actual.rsplit('/', 1)[0])
    directory_offset, directory_size = (parent.extent_location() * 2048, parent.data_length)
    inspector.close()
    split = 1173913600 + 131072
    assert split % 2048 == 0 and split < image_length
    with multi.open('r+b') as stream:
        stream.seek(directory_offset)
        directory = bytearray(stream.read(directory_size))
        pos = 0
        while pos < len(directory):
            size = directory[pos]
            if not size:
                pos = (pos // 2048 + 1) * 2048
                continue
            if directory[pos + 33:pos + 33 + directory[pos + 32]].decode('ascii') == actual.rsplit('/', 1)[1]:
                break
            pos += size
        assert pos < len(directory) and directory[-size:] == bytes(size)
        stream.seek(0, 2)
        tail_offset = (stream.tell() + 2047) // 2048 * 2048
        stream.write(bytes(tail_offset - stream.tell()))
        with repacked.open('rb') as original:
            original.seek(source_start + split)
            remaining = image_length - split
            while remaining:
                block = original.read(min(8 << 20, remaining))
                assert block
                stream.write(block)
                remaining -= len(block)
        first = bytearray(directory[pos:pos + size])
        second = bytearray(first)
        first[25] |= 128
        first[10:18] = struct.pack('<I', split) + struct.pack('>I', split)
        second[25] &= 127
        second[2:10] = struct.pack('<I', tail_offset // 2048) + struct.pack('>I', tail_offset // 2048)
        second[10:18] = struct.pack('<I', image_length - split) + struct.pack('>I', image_length - split)
        directory = directory[:pos] + first + second + directory[pos + size:-size]
        stream.seek(directory_offset)
        stream.write(directory)
if __name__ == '__main__':
    main()
