"""Run GHP's actual text setter, control parser and FFU glyph placement on CPU."""
import _ptp_source_config_e4007157ff as _ptp_config
import json
from pathlib import Path
import re
import struct
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3, UC_ARM64_REG_LR, UC_ARM64_REG_PC, UC_ARM64_REG_SP, UC_ARM64_REG_D0
from bws_ffu_font import read_uf
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_66f51862ca')
OUT = WORK / 'repair_v0.2.3'

class Renderer:
    widget_padding = 2380

    def __init__(self, image=None, font_blobs=None):
        self.image = image or (OUT / 'native/main.patched.flat').read_bytes()
        self.cpu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        self.cpu.mem_map(0, len(self.image) + 65535 & ~65535)
        self.cpu.mem_write(0, self.image)
        self.arena = 1342177280
        self.cpu.mem_map(self.arena, 4194304)
        self.source = self.arena
        self.object = self.arena + 65536
        self.manager = self.arena + 131072
        self.widget = self.arena + 1114112
        self.stop = self.arena + 4190208
        self.stack = self.arena + 4186112
        self.heap_start = self.arena + 1310720
        self.heap = self.heap_start
        self.fonts = {}
        self.instructions = 0
        self.allocations = 0
        self.stubs = {1203520, 1203632, 2441632, 2441520, 2441536, 2441664, 2441504, 2441680, 2441648, 2441616, 2441600, 2441728, 1432720, 2443040}
        for at in self.stubs:
            self.cpu.hook_add(UC_HOOK_CODE, self.stub, begin=at, end=at)
        for index, label in enumerate(('sysfont', 'advfont')):
            blob = (OUT / 'fonts' / (label + '.ffu')).read_bytes() if font_blobs is None else font_blobs[label]
            self.fonts[index] = read_uf(blob)
            raw = 1610612736 + index * 268435456
            self.cpu.mem_map(raw, len(blob) + 65535 & ~65535)
            self.cpu.mem_write(raw, blob)
            state = self.arena + 196608 + index * 327680
            self.invoke(1429536, [state, raw])
            self.cpu.mem_write(self.manager + index * 56, struct.pack('<I', 1))
            self.cpu.mem_write(self.manager + index * 56 + 16, struct.pack('<Q', state))
        self.invoke(1106016, [self.manager])

    def cstring(self, address, cap=131072):
        value = bytearray()
        while len(value) < cap:
            block = bytes(self.cpu.mem_read(address + len(value), 64))
            end = block.find(b'\x00')
            if end >= 0:
                return bytes(value) + block[:end]
            value.extend(block)
        raise AssertionError(('unterminated CPU fixture string', hex(address)))

    def invoke(self, function, args):
        for reg, value in zip((UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3), args):
            self.cpu.reg_write(reg, value)
        self.cpu.reg_write(UC_ARM64_REG_SP, self.stack)
        self.cpu.reg_write(UC_ARM64_REG_LR, self.stop)
        self.cpu.emu_start(function, self.stop, count=5000000)
        assert self.cpu.reg_read(UC_ARM64_REG_PC) == self.stop
        return self.cpu.reg_read(UC_ARM64_REG_X0)

    def stub(self, uc, at, size, userdata):
        a, b, c, d = [uc.reg_read(reg) for reg in (UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3)]
        if at == 1203520:
            result = self.heap
            self.heap += a + 15 & ~15
            self.allocations += 1
            assert self.heap < self.arena + 3932160
        elif at == 1203632:
            result = 0
        elif at == 2441632:
            result = len(self.cstring(a))
        elif at == 2441520:
            uc.mem_write(a, bytes([b & 255]) * c)
            result = a
        elif at == 2441536:
            uc.mem_write(a, bytes(uc.mem_read(b, c)))
            result = a
        elif at == 2441664:
            uc.mem_write(a, self.cstring(b) + b'\x00')
            result = a
        elif at == 2441648:
            uc.mem_write(a, self.cstring(b)[:c].ljust(c, b'\x00'))
            result = a
        elif at in (2441504, 2441680):
            aa, bb = (self.cstring(a), self.cstring(b))
            if at == 2441680:
                aa, bb = (aa[:c], bb[:c])
            result = 0 if aa == bb else 1 if aa > bb else 18446744073709551615
        elif at == 2441616:
            found = re.match(b'\\s*[-+]?\\d+', self.cstring(a))
            result = int(found[0]) & 18446744073709551615 if found else 0
        elif at in (2441600, 2441728, 2443040):
            found = re.match(b'\\s*[-+]?(?:\\d+(?:\\.\\d*)?|\\.\\d+)', self.cstring(a))
            value = float(found[0]) if found else 0.0
            uc.reg_write(UC_ARM64_REG_D0, struct.unpack('<Q', struct.pack('<d', value))[0])
            result = 0
        elif at == 1432720:
            uc.mem_write(c, bytes(4))
            uc.mem_write(d, bytes(4))
            result = 0
        else:
            raise AssertionError(hex(at))
        uc.reg_write(UC_ARM64_REG_X0, result)
        uc.reg_write(UC_ARM64_REG_PC, uc.reg_read(UC_ARM64_REG_LR))

    def render(self, text, *, font_index=1, font_size=48, spacing=-4, line_spacing=-4, padding=30, alignment=0, advance_mode=2, call_site=362636):
        from unicorn.arm64_const import UC_ARM64_REG_X19
        self.heap = self.heap_start
        self.cpu.mem_write(self.object, bytes(136))
        self.cpu.mem_write(self.widget, bytes(2560))
        self.cpu.mem_write(self.widget + self.widget_padding, struct.pack('<h', padding))
        self.cpu.mem_write(self.object + 24, struct.pack('<Q', self.manager))
        self.cpu.mem_write(self.object + 32, struct.pack('<4I', 8, font_index, 0, advance_mode))
        self.cpu.mem_write(self.object + 48, struct.pack('<2i', spacing, line_spacing))
        self.cpu.mem_write(self.object + 56, struct.pack('<2f', 1, 1))
        self.cpu.mem_write(self.object + 68, struct.pack('<I', alignment))
        self.cpu.mem_write(self.object + 72, struct.pack('<2f', 0, 0.5))
        self.cpu.mem_write(self.object + 80, struct.pack('<I', font_size))
        self.cpu.mem_write(self.object + 100, struct.pack('<f', 1))
        self.cpu.mem_write(self.source, text.encode('utf-8') + b'\x00')
        self.cpu.reg_write(UC_ARM64_REG_X0, self.object)
        self.cpu.reg_write(UC_ARM64_REG_X1, self.source)
        self.cpu.reg_write(UC_ARM64_REG_X19, self.widget)
        self.cpu.reg_write(UC_ARM64_REG_SP, self.stack)
        self.cpu.reg_write(UC_ARM64_REG_LR, self.stop)
        self.cpu.emu_start(call_site, call_site + 4, count=5000000)
        assert self.cpu.reg_read(UC_ARM64_REG_PC) == call_site + 4
        nodes, = struct.unpack('<Q', self.cpu.mem_read(self.object, 8))
        count, = struct.unpack('<I', self.cpu.mem_read(self.object + 16, 4))
        glyphs = []
        for index in range(count):
            raw = bytes(self.cpu.mem_read(nodes + index * 80, 80))
            code, length = struct.unpack_from('<II', raw, 68)
            char = code.to_bytes(length, 'big').decode('utf-8')
            center, y = struct.unpack_from('<2f', raw, 40)
            half, = struct.unpack_from('<f', raw, 24)
            scale, = struct.unpack_from('<f', raw, 32)
            color_index, color_word = struct.unpack_from('<iI', raw, 56)
            glyphs.append(dict(char=char, x=center, y=y, right=center + half * scale, left=center - half * scale, bytes=length, color_index=color_index, color_word=color_word))
        lines = []
        for glyph in glyphs:
            if not lines or abs(lines[-1]['y'] - glyph['y']) > 0.05:
                lines.append(dict(y=glyph['y'], text='', right=0.0, left=glyph['left']))
            line = lines[-1]
            line['text'] += glyph['char']
            line['right'] = max(line['right'], glyph['right'])
        return dict(text=text, glyphs=count, lines=lines, placements=glyphs, flag=struct.unpack('<I', self.cpu.mem_read(self.object + 32, 4))[0])

def main():
    renderer = Renderer()
    for text in ('~GH~' + '中' * 60, '~GH~' + '中' * 25 + '。' + '文' * 30, '~GH~#Color[1]「' + '中' * 55 + '。」', '~GH~#Scale[2]「中文放大字」', '原有系统文字'):
        print(json.dumps(renderer.render(text), ensure_ascii=False))
if __name__ == '__main__':
    main()
