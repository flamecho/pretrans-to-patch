"""Read-only donor matching; normalized hits remain contextual candidates."""
from collections import defaultdict
from pathlib import Path
import json, re, sqlite3, struct, unicodedata, zipfile, zlib

def norm(text):
    return re.sub('\\s+', '', unicodedata.normalize('NFKC', text))

def translation_table(path):
    exact, normalized = (defaultdict(set), defaultdict(set))
    with zipfile.ZipFile(path) as z, sqlite3.connect(':memory:') as db:
        member, = [entry for entry in z.infolist() if entry.filename.endswith('.sqlite')]
        try:
            payload = z.read(member)
        except zipfile.BadZipFile as error:
            if 'and header' not in str(error):
                raise
            with path.open('rb') as stream:
                stream.seek(member.header_offset)
                header = struct.unpack('<4s5H3I2H', stream.read(30))
                assert header[0] == b'PK\x03\x04' and (not header[2] & 1)
                assert header[3] == member.compress_type == zipfile.ZIP_DEFLATED
                stream.seek(header[-2] + header[-1], 1)
                payload = zlib.decompress(stream.read(member.compress_size), -15)
        assert len(payload) == member.file_size and zlib.crc32(payload) == member.CRC
        db.deserialize(payload)
        for source, origin, body in db.execute('select source, origin, machineTrans from artificialtrans'):
            translation = json.loads(body or '{}').get('rengong')
            if isinstance(translation, str) and translation.strip():
                for key in {source, origin} - {None, ''}:
                    exact[key].add(translation)
                    normalized[norm(key)].add(translation)
    return (exact, normalized)
