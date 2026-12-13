"""Verify the original XCI program, NSO segments and Sorayume ROMFS inputs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
from night_ns_resources import ResourceReader
from prepare_shini import archive, main_nso, cnmt, check_program
from audit_shini_translation import flat_nso
from nca_stream_romfs import parse_xci

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def flat_zbic(main, work):
    flags, = struct.unpack_from('<I', main, 12)
    if not flags & 128:
        return flat_nso(main)
    sys.path.insert(0, str(work / 'dependencies'))
    import zbic
    image = bytearray()
    for i, header in enumerate((16, 32, 48)):
        start, addr, size = struct.unpack_from('<III', main, header)
        compressed, = struct.unpack_from('<I', main, 96 + i * 4)
        chunk = main[start:start + (compressed if flags & 1 << i else size)]
        if flags & 1 << i:
            assert chunk.startswith(b'ZBIC')
            chunk = zbic.decompress(chunk)
        assert len(chunk) == size and len(image) <= addr
        if flags & 8 << i:
            assert hashlib.sha256(chunk).digest() == main[160 + i * 32:192 + i * 32]
        image.extend(b'\x00' * (addr - len(image)))
        image.extend(chunk)
    return bytes(image)

def prepare(source, work):
    r = ResourceReader(source, work)
    try:
        assert r.nca.title_id == 72311169569128448
        meta, = [off for name, off, size in parse_xci(str(source)) if '.cnmt.' in name]
        info = cnmt(source, meta, r.keys)
        assert info['title_id'] == r.nca.title_id and info['version'] == 0
        record, = [item for item in info['contents'] if item['kind'] == 1]
        check = check_program(r.nca, record)
        assert check['cnmt_match']
        output = {}
        for name in r.entries:
            if not re.fullmatch('(?:SCRDATA|FONTDATA)\\.(?:ARC|BIN)|omake/\\d\\dst\\.dat', name):
                continue
            data = r.read(name)
            dest = work / 'resources' / name
            dest.parent.mkdir(exist_ok=True, parents=True)
            dest.write_bytes(data)
            output[name] = {'bytes': len(data), 'sha256': sha(data)}
        assert len(output) == 12
        main = main_nso(r.nca)
        (work / 'main').write_bytes(main)
        entries, payload = archive.load(work / 'resources/FONTDATA.BIN', work / 'resources/FONTDATA.ARC')
        fonts = {}
        for entry in entries:
            data = archive.unpack_entry(payload, entry)
            (work / (entry['name'] + '.bin')).write_bytes(data)
            fonts[entry['name']] = {'size': len(data), 'head': data[:18].hex()}
        summary = {'title_id': '0100E6A027760000', 'program_sha256': check['sha256'], 'main_sha256': sha(main), 'romfs': output, 'fonts': fonts, 'verified_ivfc_blocks': len(r.verified.checked)}
        (work / 'source_verification.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print('Verified source and native ExeFS', summary['program_sha256'], len(main), fonts, flush=True)
        flat = flat_zbic(main, work)
        (work / 'main.flat').write_bytes(flat)
        print('NSO decompression and segment SHA-256 PASS', len(flat), flush=True)
    finally:
        r.close()
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('work', type=Path)
    a = p.parse_args()
    prepare(a.source, a.work)
