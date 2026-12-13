"""Read-only intake of this title's existing release and translation archive."""
import _ptp_source_config_ddac50ad89 as _ptp_config
from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sqlite3
import struct
import sys
import zipfile
import zlib
WORK = Path(__file__).resolve().parent
ROOT = WORK.parent
sys.path.insert(0, str(ROOT / 'tools'))
from build_bws_patch import CPK
from bws_ffu_font import read_uf, write_uf

def sha(data):
    return hashlib.sha256(data).hexdigest()

def read_zip_member(archive, member):
    """Allow the known mismatched ZIP filename encoding, validating size/CRC."""
    try:
        return archive.read(member)
    except zipfile.BadZipFile as error:
        if 'and header' not in str(error):
            raise
        with Path(archive.filename).open('rb') as stream:
            stream.seek(member.header_offset)
            header = struct.unpack('<4s5H3I2H', stream.read(30))
            assert header[0] == b'PK\x03\x04' and (not header[2] & 1)
            assert header[3] == member.compress_type
            stream.seek(header[-2] + header[-1], 1)
            compressed = stream.read(member.compress_size)
            if member.compress_type == zipfile.ZIP_STORED:
                result = compressed
            elif member.compress_type == zipfile.ZIP_DEFLATED:
                result = zlib.decompress(compressed, -15)
            else:
                raise ValueError(f'Unsupported ZIP method {member.compress_type}')
        assert len(result) == member.file_size and zlib.crc32(result) == member.CRC
        return result

def main():
    output = WORK / 'baseline'
    output.mkdir(exist_ok=True)
    release, = Path(_ptp_config.value('input_9cd0c25902')).glob('*猛獣たちとお姫様*v1.0.0*.zip')
    database, = Path(_ptp_config.value('input_aa0b7d5a90')).glob('*猛獣たちとお姫様*.zip')
    result = {'release': str(release), 'release_sha256': sha(release.read_bytes()), 'translation_archive': str(database), 'translation_archive_sha256': sha(database.read_bytes()), 'runtime_tested': False, 'font_preview_approved': False}
    with zipfile.ZipFile(release) as archive:
        result['release_members'] = {m.filename: m.file_size for m in archive.infolist()}
        assert archive.testzip() is None
        for member in archive.infolist():
            if member.is_dir():
                continue
            if member.filename.lower().endswith(('.cpk', '.ips', '.ips32')):
                destination = output / 'payload' / member.filename
            else:
                destination = output / 'documentation' / member.filename
            assert destination.resolve().is_relative_to(output.resolve())
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(archive.read(member))
        result['release_documentation'] = []
        for file in (output / 'documentation').rglob('*'):
            if file.is_file() and file.suffix.lower() in ('.txt', '.md', '.json'):
                text = file.read_text('utf-8-sig', errors='replace')
                result['release_documentation'].append({'file': str(file), 'preview': text[:1800]})
    with zipfile.ZipFile(database) as archive:
        result['translation_archive_members'] = {m.filename: m.file_size for m in archive.infolist()}
        for member in archive.infolist():
            if member.is_dir():
                continue
            data = read_zip_member(archive, member)
            if member.filename.endswith('.sqlite'):
                destination = output / 'translation.sqlite'
                assert not destination.exists() or destination.read_bytes() == data
                destination.write_bytes(data)
                connection = sqlite3.connect(f'file:{destination.as_posix()}?mode=ro', uri=True)
                try:
                    result['db_tables'] = connection.execute("select name,sql from sqlite_master where type='table'").fetchall()
                    result['db_rows'] = connection.execute('select count(*) from artificialtrans').fetchone()[0]
                    result['db_samples'] = connection.execute('select source,origin,machineTrans from artificialtrans limit 5').fetchall()
                    keys = Counter()
                    for body, in connection.execute('select machineTrans from artificialtrans'):
                        keys.update(json.loads(body or '{}').keys())
                    result['db_translation_fields'] = dict(keys)
                finally:
                    connection.close()
                result['db_sha256'] = sha(data)
            else:
                destination = output / 'translation_provenance' / Path(member.filename).name
                destination.parent.mkdir(exist_ok=True)
                destination.write_bytes(data)
                if len(data) < 100000 and destination.suffix in ('.txt', '.md'):
                    result.setdefault('db_provenance_text', []).append(data.decode('utf-8-sig', errors='replace'))
    result['baseline_fonts'] = {}
    for path in (output / 'payload').rglob('SYSTEM.CPK'):
        archive = CPK(str(path))
        try:
            result['system_inventory'] = [{k: row[k] for k in ('name', 'FileSize', 'ExtractSize')} for row in archive.entries]
            for row in archive.entries:
                if not row['name'].lower().endswith('.ffu'):
                    continue
                data = archive.raw(row)
                font = read_uf(data)
                assert write_uf(font) == data
                dest = output / 'fonts' / row['name']
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
                result['baseline_fonts'][row['name']] = {'sha256': sha(data), 'glyphs': len(font.glyphs), 'dimensions': Counter((f'{w}x{h}' for w, h, _ in font.glyphs)).most_common(12), 'palette': [list(font.prefix[8 + 4 * i:12 + 4 * i]) for i in range(16)]}
        finally:
            archive.f.close()
    (WORK / 'intake.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in result.items() if k not in ('system_inventory',)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
