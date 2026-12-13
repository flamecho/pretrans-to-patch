"""Read the verified plain IVFC/CTR RomFS variant without logging key data."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import PurePosixPath
import struct
from Crypto.Cipher import AES
from Crypto.Util import Counter
from nsp_nca_romfs import Nsp, load_keys, xts_decrypt

class PlainRomfs:

    def __init__(self, source, keyset, title_id):
        self.nsp = Nsp(source)
        try:
            keys = load_keys(keyset)
            header_key = bytes.fromhex(keys['header_key'])
            programs = []
            for name, offset, size in self.nsp.entries:
                if not name.endswith('.nca'):
                    continue
                header = xts_decrypt(header_key[:16], header_key[16:], 0, self.nsp.read(offset, 3072))
                if header[512:516] != b'NCA3':
                    raise ValueError('NCA header did not decrypt')
                if header[517] == 0 and struct.unpack_from('<Q', header, 528)[0] == title_id:
                    programs.append((name, offset, size, header))
            if len(programs) != 1:
                raise ValueError('Expected one matching Program NCA; updates need a separate workflow')
            self.name, self.nca_offset, self.nca_size, header = programs[0]
            rights = header[560:576]
            generation = max(header[518], header[544])
            if rights == bytes(16) or not generation:
                raise ValueError('This adapter requires the verified ticket/CTR source variant')
            ticket = self.nsp.tik_for(rights)
            if ticket is None:
                raise ValueError('No matching source ticket')
            titlekek = bytes.fromhex(keys[f'titlekek_{generation - 1:02x}'])
            self.key = AES.new(titlekek, AES.MODE_ECB).decrypt(ticket[384:400])
            sections = []
            for index in range(4):
                fs = header[1024 + index * 512:1536 + index * 512]
                if fs[8:12] != b'IVFC':
                    continue
                start, end = struct.unpack_from('<II', header, 576 + index * 16)
                if not 0 <= start * 512 < end * 512 <= self.nca_size:
                    raise ValueError('NCA section outside member')
                if struct.unpack_from('<QQ', fs, 376) != (0, 0):
                    raise ValueError("Compressed RomFS is outside this adapter's scope")
                levels = [struct.unpack_from('<QQQ', fs, 24 + i * 24) for i in range(6)]
                levels = [(offset, size) for offset, size, _ in levels if size]
                base, size = levels[-1]
                if base + size > (end - start) * 512:
                    raise ValueError('IVFC data layer outside section')
                sections.append((start * 512, base, size, struct.unpack_from('<Q', fs, 320)[0]))
            if len(sections) != 1:
                raise ValueError('Expected one plain IVFC data section')
            self.section_start, self.base, self.size, self.counter_high = sections[0]
            values = struct.unpack('<10Q', self.read(0, 80))
            if values[0] != 80:
                raise ValueError('RomFS header validation failed')
            self.header = values
        except BaseException:
            self.nsp.f.close()
            raise

    def close(self):
        self.nsp.f.close()

    def read(self, offset, size):
        if offset < 0 or size < 0 or offset + size > self.size:
            raise ValueError('RomFS read outside data layer')
        relative = self.section_start + self.base + offset
        aligned = relative & ~15
        pad = relative - aligned
        raw = self.nsp.read(self.nca_offset + aligned, size + pad + 15 & ~15)
        iv = self.counter_high << 64 | aligned >> 4
        cipher = AES.new(self.key, AES.MODE_CTR, counter=Counter.new(128, initial_value=iv))
        return cipher.decrypt(raw)[pad:pad + size]

    def files(self):
        _, _, _, directory_offset, directory_size, _, _, file_offset, file_size, data_offset = self.header
        directories = self.read(directory_offset, directory_size)
        files = self.read(file_offset, file_size)
        null = 4294967295
        seen_directories, seen_files, result = (set(), set(), {})

        def walk(offset, prefix):
            if offset in seen_directories or offset + 24 > len(directories):
                raise ValueError('Invalid or repeated RomFS directory reference')
            seen_directories.add(offset)
            _, _, child, entry, _, length = struct.unpack_from('<6I', directories, offset)
            if offset + 24 + length > len(directories):
                raise ValueError('Directory name outside metadata')
            name = directories[offset + 24:offset + 24 + length].decode('utf-8')
            path = prefix + (name + '/' if name else '')
            while entry != null:
                if entry in seen_files or entry + 32 > len(files):
                    raise ValueError('Invalid or repeated RomFS file reference')
                seen_files.add(entry)
                _, next_entry, start, size, _, length = struct.unpack_from('<IIQQII', files, entry)
                if entry + 32 + length > len(files) or data_offset + start + size > self.size:
                    raise ValueError('RomFS file outside metadata/data layer')
                name = files[entry + 32:entry + 32 + length].decode('utf-8')
                full = path + name
                parts = PurePosixPath(full).parts
                if not parts or any((part in {'.', '..'} or '\\' in part or ':' in part for part in parts)):
                    raise ValueError('Unsafe RomFS member path')
                if full in result:
                    raise ValueError('Duplicate RomFS path')
                result[full] = (data_offset + start, size)
                entry = next_entry
            while child != null:
                walk(child, path)
                child = struct.unpack_from('<I', directories, child + 4)[0]
        walk(0, '')
        physical = set()
        offset = 0
        while offset < len(files):
            if offset + 32 > len(files):
                raise ValueError('Incomplete RomFS file-table record')
            physical.add(offset)
            length = struct.unpack_from('<I', files, offset + 28)[0]
            offset += 32 + (length + 3 & ~3)
        if offset != len(files) or physical != seen_files:
            raise ValueError('RomFS tree/table differ; orphan recovery needs separate analysis')
        return result
