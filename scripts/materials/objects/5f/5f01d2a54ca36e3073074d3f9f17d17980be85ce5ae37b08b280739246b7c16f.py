"""Verify packaged Flower & Snow glyphs with the original ARM64 font consumers."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from unicorn import Uc, UC_ARCH_ARM64, UC_HOOK_CODE, UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_LR, UC_ARM64_REG_PC, UC_ARM64_REG_SP, UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3, UC_ARM64_REG_X22
from build_bws_patch import CPK
from bws_ffu_font import read_uf, utf8key
LOADER, DECODE, LOOKUP, FOUND = (1268208, 1272512, 1272864, 1273020)

class FontCPU:

    def __init__(self, image):
        self.machine = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        self.machine.mem_map(0, len(image) + 65535 & ~65535)
        self.machine.mem_write(0, image)
        self.state, self.raw = (1073741824, 1090519040)
        self.machine.mem_map(self.state, 524288)
        self.machine.mem_map(self.raw, 67108864)
        self.scratch = self.state + 262144
        self.stack, self.stop = (self.state + 520192, self.state + 524032)
        self.machine.hook_add(UC_HOOK_CODE, self.found, begin=FOUND, end=FOUND)

    def found(self, cpu, address, size, userdata):
        self.entry = cpu.reg_read(UC_ARM64_REG_X22)
        cpu.reg_write(UC_ARM64_REG_PC, self.stop)

    def call(self, site, *args):
        cpu = self.machine
        for register, value in zip((UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3), args):
            cpu.reg_write(register, value)
        cpu.reg_write(UC_ARM64_REG_SP, self.stack)
        cpu.reg_write(UC_ARM64_REG_LR, self.stop)
        cpu.emu_start(site, self.stop, count=100000)
        assert cpu.reg_read(UC_ARM64_REG_PC) == self.stop
        return cpu.reg_read(UC_ARM64_REG_X0) & 4294967295

    def load(self, blob):
        self.machine.mem_write(self.state, bytes(262144))
        self.machine.mem_write(self.raw, blob)
        assert self.call(LOADER, self.state, self.raw) == 0
        assert self.machine.mem_read(self.state + 8, 1) == b'\x01'
        self.table, = struct.unpack('<I', self.machine.mem_read(self.raw + 24, 4))

    def lookup(self, code):
        self.entry = None
        result = self.call(LOOKUP, self.state, code, self.scratch + 16, self.scratch + 20)
        if self.entry is None:
            assert result == 4294967295
            return None
        index, remainder = divmod(self.entry - self.raw - self.table, 8)
        assert index >= 0 and remainder == 0
        return index

    def decode(self, char):
        data = char.encode('utf-8')
        self.machine.mem_write(self.scratch, data + b'\x00')
        assert self.call(DECODE, self.state, self.scratch, self.scratch + 16) == 0
        assert struct.unpack('<2I', self.machine.mem_read(self.scratch + 16, 8)) == (utf8key(char), len(data))

def check_native_strings(payload, rows):
    from repair_mouju_display import WORK
    original = (WORK / 'main.flat').read_bytes()
    assert payload.startswith(b'PATCH') and payload.endswith(b'EOF')
    position, sites = (5, 0)
    for row in rows:
        address = int.from_bytes(payload[position:position + 3], 'big') - 256
        length = int.from_bytes(payload[position + 3:position + 5], 'big')
        position += 5
        assert address == int(row['address'], 16)
        assert original[address:original.index(0, address)].decode('utf-8') == row['source']
        assert payload[position:position + length] == row['target'].encode('utf-8') + b'\x00'
        for site in map(lambda value: int(value, 16), row['callers']):
            add, = struct.unpack_from('<I', original, site)
            assert add & 4290772992 == 2432696320
            register = add >> 5 & 31
            base, page = next(((base, page) for base in range(site - 4, site - 33, -4) for page, in (struct.unpack_from('<I', original, base),) if page & 2667577375 == 2415919104 | register))
            immediate = page >> 29 & 3 | (page >> 5 & 524287) << 2
            if immediate & 1 << 20:
                immediate -= 1 << 21
            assert (base & ~4095) + (immediate << 12) + (add >> 10 & 4095) == address
            sites += 1
        position += length
    assert position == len(payload) - 3
    return dict(original_pointer_sites=sites, patched_display_strings=len(rows))

def check_fonts(source_path, legacy_path, current_path, metadata, required):
    from repair_mouju_display import FONT, WORK
    cpu = FontCPU((WORK / 'main.flat').read_bytes())
    source, old, current = (CPK(str(path)) for path in (source_path, legacy_path, current_path))
    indexes = [{entry['name']: entry for entry in archive.entries} for archive in (source, old, current)]
    proof = {}
    try:
        for name, spec in metadata.items():
            original_blob, old_blob, new_blob = (archive.raw(index[name]) for archive, index in zip((source, old, current), indexes, strict=True))
            original, font = (read_uf(original_blob), read_uf(new_blob))
            assert font.prefix == original.prefix and font.footer == original.footer
            assert all((font.mapping[code] == index for code, index in original.mapping.items()))
            cpu.load(old_blob)
            missing = [char for char in sorted(required) if char in '让这么谁还吗边别归门龙听来见过们' and cpu.lookup(utf8key(char)) is None]
            if not name.endswith('sysfont.ffu'):
                assert missing, name
            cpu.load(new_blob)
            face = ImageFont.truetype(str(FONT), spec['size'])
            palette = np.frombuffer(font.prefix[8:72], dtype=np.uint8).reshape((16, 4))
            checked = 0
            for char in sorted(required):
                code = utf8key(char)
                cpu.decode(char)
                assert cpu.lookup(code) == font.mapping[code], (name, char)
                width, height, pixels = font.glyphs[font.mapping[code]]
                if char.isspace():
                    continue
                mask = Image.new('L', ((width + 7) // 8 * 8, height))
                left, _, _, _ = face.getbbox(char, anchor='ls')
                ImageDraw.Draw(mask).text((max(0, -left), spec['baseline']), char, font=face, fill=255, anchor='ls')
                covered = np.frombuffer(mask.tobytes(), dtype=np.uint8)
                packed = np.frombuffer(pixels, dtype=np.uint8)
                colors = np.empty(covered.size, dtype=np.uint8)
                colors[::2], colors[1::2] = (packed >> 4, packed & 15)
                actual = palette[colors]
                assert np.all(actual[covered == 0, 3] == 0) and np.all(actual[covered == 255] == 255), (name, char)
                checked += 1
            proof[name] = dict(native_decoded_and_found=len(required), native_glyphs=len(font.glyphs), pixel_checks=checked, old_missing_examples=missing)
    finally:
        for archive in (source, old, current):
            archive.f.close()
    return proof
