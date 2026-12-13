import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import collections
import json
import struct
import zlib
SIGNATURE = b'XP3\r\n \n\x1a\x8bg\x01'

def chunks(data):
    pos = 0
    while pos < len(data):
        assert pos + 12 <= len(data), ('Truncated chunk', pos)
        tag, size = struct.unpack_from('<4sQ', data, pos)
        end = pos + 12 + size
        assert end <= len(data), (tag, pos, size, len(data))
        yield (tag, data[pos + 12:end])
        pos = end
    assert pos == len(data)

class XP3:

    def __init__(self, path):
        self.path = Path(path)
        self.size = self.path.stat().st_size
        self.entries = []
        self.index_blocks = []
        with self.path.open('rb') as stream:
            assert stream.read(11) == SIGNATURE
            pointer = struct.unpack('<Q', stream.read(8))[0]
            seen = set()
            while True:
                assert pointer not in seen
                seen.add(pointer)
                assert 0 < pointer < self.size
                stream.seek(pointer)
                flags = stream.read(1)[0]
                stored = struct.unpack('<Q', stream.read(8))[0]
                original = struct.unpack('<Q', stream.read(8))[0] if flags & 7 == 1 else stored
                assert flags & 7 in (0, 1), flags
                raw = stream.read(stored)
                assert len(raw) == stored
                data = zlib.decompress(raw) if flags & 7 else raw
                assert len(data) == original
                self.index_blocks.append({'offset': pointer, 'flags': flags, 'stored': stored, 'original': original})
                for tag, payload in chunks(data):
                    assert tag == b'File', tag
                    record = {}
                    for subtype, subdata in chunks(payload):
                        if subtype == b'info':
                            entry_flags, orig, packed, nlen = struct.unpack_from('<IQQH', subdata)
                            assert len(subdata) >= 22 + nlen * 2, (len(subdata), nlen)
                            tail = subdata[22 + nlen * 2:]
                            assert not tail.strip(b'\x00'), ('info suffix', tail.hex())
                            record.update(name=subdata[22:22 + nlen * 2].decode('utf-16le'), flags=entry_flags, original_size=orig, stored_size=packed)
                        elif subtype == b'segm':
                            assert len(subdata) % 28 == 0
                            record['segments'] = [struct.unpack_from('<IQQQ', subdata, p) for p in range(0, len(subdata), 28)]
                        elif subtype == b'adlr':
                            assert len(subdata) == 4
                            record['adler'] = struct.unpack('<I', subdata)[0]
                        elif subtype == b'time':
                            assert len(subdata) == 8
                            record['filetime'] = struct.unpack('<Q', subdata)[0]
                        else:
                            raise ValueError(('Unknown XP3 chunk', subtype))
                    assert all((k in record for k in ('name', 'segments', 'adler')))
                    for fl, off, orig, packed in record['segments']:
                        assert fl in (0, 1) and off + packed <= self.size
                    self.entries.append(record)
                if not flags & 128:
                    break
                pointer = struct.unpack('<Q', stream.read(8))[0]
        self.records = {e['name']: e for e in self.entries}
        assert len(self.records) == len(self.entries)

    def read(self, name):
        parts = []
        with self.path.open('rb') as stream:
            for flags, offset, original, stored in self.records[name]['segments']:
                stream.seek(offset)
                raw = stream.read(stored)
                assert len(raw) == stored
                part = zlib.decompress(raw) if flags & 1 else raw
                assert len(part) == original
                parts.append(part)
        return b''.join(parts)
if __name__ == '__main__':
    root = Path(_ptp_config.value('input_0a0cc551d6'))
    work = Path(__file__).resolve().parent
    for basename in ['data', 'fgimage', 'voice']:
        archive = XP3(root / (basename + '.xp3'))
        (work / f'codex_{basename}_index.json').write_text(json.dumps(archive.entries, ensure_ascii=False, indent=1), encoding='utf-8')
        print(basename, 'entries', len(archive.entries), 'blocks', archive.index_blocks, 'types', dict(collections.Counter((Path(e['name']).suffix.lower() for e in archive.entries))))
