"""PCSG01049 PSARC reader/writer (same header and block assumptions revalidated); unchanged block bytes are retained."""
import struct, zlib, hashlib
from pathlib import Path

class Psarc:

    def __init__(self, path):
        self.path = Path(path)
        self.raw = self.path.read_bytes()
        magic, self.version, algorithm, self.toc_size, self.entry_size, self.count, self.block_size, self.flags = struct.unpack('>4sI4sIIIII', self.raw[:32])
        assert (magic, self.version, algorithm, self.entry_size, self.block_size, self.flags) == (b'PSAR', 65540, b'zlib', 30, 65536, 0)
        self.entries = []
        for i in range(self.count):
            e = self.raw[32 + i * 30:62 + i * 30]
            self.entries.append({'digest': e[:16], 'index': int.from_bytes(e[16:20], 'big'), 'size': int.from_bytes(e[20:25], 'big'), 'offset': int.from_bytes(e[25:30], 'big')})
        self.block_table = self.raw[32 + self.count * 30:self.toc_size]
        assert len(self.block_table) % 2 == 0
        self.block_sizes = list(struct.unpack('>' + str(len(self.block_table) // 2) + 'H', self.block_table))
        self.names = self.read_index(0).decode('utf8').splitlines()
        assert len(self.names) == self.count - 1
        self.byname = dict(zip(self.names, range(1, self.count)))
        assert len(self.byname) == len(self.names)

    def blocks(self, index):
        e = self.entries[index]
        cursor = e['offset']
        out = []
        for j in range((e['size'] + self.block_size - 1) // self.block_size):
            stored = self.block_sizes[e['index'] + j]
            length = stored or self.block_size
            raw = self.raw[cursor:cursor + length]
            assert len(raw) == length
            out.append((stored, raw))
            cursor += length
        return out

    def read_index(self, index):
        e = self.entries[index]
        out = []
        for j, (stored, raw) in enumerate(self.blocks(index)):
            expected = min(self.block_size, e['size'] - j * self.block_size)
            if len(raw) == expected:
                data = raw
            else:
                data = zlib.decompress(raw)
            assert len(data) == expected, (index, j, len(data), expected)
            out.append(data)
        result = b''.join(out)
        assert len(result) == e['size']
        return result

    def read(self, name):
        return self.read_index(self.byname[name])

    def rebuild(self, path, replacements):
        assert set(replacements) <= set(self.names)
        blocks = []
        entries = []
        totalblocks = 0
        for i, e in enumerate(self.entries):
            name = self.names[i - 1] if i else None
            if name in replacements:
                data = bytes(replacements[name])
                encoded = []
                for start in range(0, len(data), self.block_size):
                    original = data[start:start + self.block_size]
                    compressed = zlib.compress(original, 9)
                    raw = compressed if len(compressed) < len(original) else original
                    encoded.append((len(raw) % self.block_size, raw))
                size = len(data)
            else:
                encoded = self.blocks(i)
                size = e['size']
            entries.append({'digest': e['digest'], 'index': totalblocks, 'size': size})
            totalblocks += len(encoded)
            blocks.append(encoded)
        toc_size = 32 + len(entries) * 30 + totalblocks * 2
        cursor = toc_size
        toc = bytearray()
        sizes = bytearray()
        payload = bytearray()
        for e, encoded in zip(entries, blocks):
            toc += e['digest'] + e['index'].to_bytes(4, 'big') + e['size'].to_bytes(5, 'big') + cursor.to_bytes(5, 'big')
            for stored, raw in encoded:
                sizes += struct.pack('>H', stored)
                payload += raw
                cursor += len(raw)
        header = struct.pack('>4sI4sIIIII', b'PSAR', self.version, b'zlib', toc_size, 30, self.count, self.block_size, self.flags)
        output = Path(path)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(header + toc + sizes + payload)
        check = Psarc(output)
        assert check.names == self.names
        proof = []
        for name in self.names:
            old = self.read(name)
            new = check.read(name)
            expected = replacements.get(name, old)
            assert new == expected, name
            if name not in replacements:
                assert check.blocks(check.byname[name]) == self.blocks(self.byname[name]), name
            proof.append({'name': name, 'changed': old != new, 'bytes': len(new), 'sha256': hashlib.sha256(new).hexdigest(), 'unchanged_compressed_blocks_preserved': name not in replacements})
        return proof
