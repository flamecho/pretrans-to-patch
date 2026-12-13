"""Isolated original ARM64 UF reader and text parser; no game/GPU is launched."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *
from native_image import image
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_INVALID
from unicorn.arm64_const import *

class NativeCore:

    def __init__(self, fonts=None):
        self.flat, self.relocations = image()
        self.cpu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        self.cpu.mem_map(0, len(self.flat) + 65535 & ~65535)
        self.cpu.mem_write(0, self.flat)
        self.arena = 1073741824
        self.cpu.mem_map(self.arena, 16777216)
        self.source, self.object, self.manager = (self.arena, self.arena + 65536, self.arena + 131072)
        self.stop, self.stack = (self.arena + 16773120, self.arena + 16769024)
        self.heap_start, self.heap = (self.arena + 1572864, self.arena + 1572864)
        self.last_function = None
        self.stub_counts = Counter()
        self.imports = {}
        unresolved = {r['offset']: r['name'] for r in self.relocations['unresolved_external_symbols']}
        for at in range(2263616 - 8192, 2263616, 4):
            if at + 12 > len(self.flat):
                continue
            w0, w1, w2 = struct.unpack_from('<3I', self.flat, at)
            if w0 & 2667577375 == 2415919120 and w1 & 4290774015 == 4181721617:
                immediate = (w0 >> 5 & 524287) << 2 | w0 >> 29 & 3
                if immediate & 1 << 20:
                    immediate -= 1 << 21
                target = (at & ~4095) + (immediate << 12) + (w1 >> 10 & 4095) * 8
                if target in unresolved:
                    self.imports[at] = unresolved[target]
        self.stub_functions = {1000480: 'local_alloc', 1000592: 'local_free', 1224592: 'no_gpu_cache_query'}
        for at in self.imports:
            self.cpu.hook_add(UC_HOOK_CODE, self.stub, begin=at, end=at)
        for at in self.stub_functions:
            self.cpu.hook_add(UC_HOOK_CODE, self.stub, begin=at, end=at)
        self.cpu.hook_add(UC_HOOK_MEM_INVALID, self.invalid)
        for index, label in enumerate(('sysfont', 'advfont', 'font_Normal')):
            blob = (WORK / 'original_fonts' / (label + '.ffu')).read_bytes() if fonts is None else fonts[label]
            raw_address = 1610612736 + index * 268435456
            self.cpu.mem_map(raw_address, len(blob) + 65535 & ~65535)
            self.cpu.mem_write(raw_address, blob)
            state = self.arena + 196608 + index * 327680
            result = self.invoke(1220208, [state, raw_address])
            assert result == 0, (label, 'original UF initialization failed', result)
            self.cpu.mem_write(self.manager + index * 56, struct.pack('<I', 1))
            self.cpu.mem_write(self.manager + index * 56 + 16, struct.pack('<Q', state))
        self.font_states = [self.arena + 196608 + i * 327680 for i in range(3)]
        self.initial_heap = self.heap

    def invalid(self, cpu, access, address, size, value, user):
        raise AssertionError(('bounded native probe invalid memory', hex(self.last_function or 0), hex(cpu.reg_read(UC_ARM64_REG_PC)), hex(address), access, size))

    def invoke(self, function, args=(), *, instruction_limit=3000000):
        self.last_function = function
        for register, value in zip((UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3, UC_ARM64_REG_X4, UC_ARM64_REG_X5, UC_ARM64_REG_X6, UC_ARM64_REG_X7), args):
            self.cpu.reg_write(register, value)
        self.cpu.reg_write(UC_ARM64_REG_SP, self.stack)
        self.cpu.reg_write(UC_ARM64_REG_LR, self.stop)
        self.cpu.emu_start(function, self.stop, count=instruction_limit)
        assert self.cpu.reg_read(UC_ARM64_REG_PC) == self.stop, ('instruction cap', hex(function), hex(self.cpu.reg_read(UC_ARM64_REG_PC)))
        return self.cpu.reg_read(UC_ARM64_REG_X0)

    def cstring(self, address, limit=131072):
        result = bytearray()
        while len(result) < limit:
            raw = bytes(self.cpu.mem_read(address + len(result), 64))
            stop = raw.find(b'\x00')
            if stop >= 0:
                return bytes(result) + raw[:stop]
            result.extend(raw)
        raise AssertionError('bounded string read exceeded')

    def stub(self, cpu, at, size, user):
        name = self.stub_functions.get(at) or self.imports[at]
        self.stub_counts[name] += 1
        a, b, c, d = [cpu.reg_read(reg) for reg in (UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3)]
        if name == 'local_alloc':
            result = self.heap
            self.heap += a + 15 & ~15
            assert self.heap < self.arena + 15728640
        elif name == 'local_free':
            result = 0
        elif name == 'no_gpu_cache_query':
            cpu.mem_write(c, bytes(4))
            cpu.mem_write(d, bytes(4))
            result = 0
        elif name in ('strlen',):
            result = len(self.cstring(a))
        elif name in ('memcpy', 'memmove'):
            cpu.mem_write(a, bytes(cpu.mem_read(b, c)))
            result = a
        elif name == 'memset':
            cpu.mem_write(a, bytes([b & 255]) * c)
            result = a
        elif name == 'strcpy':
            cpu.mem_write(a, self.cstring(b) + b'\x00')
            result = a
        elif name == 'strncpy':
            cpu.mem_write(a, self.cstring(b)[:c].ljust(c, b'\x00'))
            result = a
        elif name in ('strcmp', 'strncmp'):
            aa, bb = (self.cstring(a), self.cstring(b))
            if name == 'strncmp':
                aa, bb = (aa[:c], bb[:c])
            result = 0 if aa == bb else 1 if aa > bb else 18446744073709551615
        elif name in ('atoi', 'strtol'):
            match = re.match(b'\\s*[-+]?\\d+', self.cstring(a))
            result = int(match[0]) & 18446744073709551615 if match else 0
        elif name in ('atof', 'strtod'):
            match = re.match(b'\\s*[-+]?(?:\\d+(?:\\.\\d*)?|\\.\\d+)', self.cstring(a))
            value = float(match[0]) if match else 0.0
            cpu.reg_write(UC_ARM64_REG_D0, struct.unpack('<Q', struct.pack('<d', value))[0])
            result = 0
        else:
            raise AssertionError(('unapproved imported operation in isolated probe', name, hex(at)))
        cpu.reg_write(UC_ARM64_REG_X0, result)
        cpu.reg_write(UC_ARM64_REG_PC, cpu.reg_read(UC_ARM64_REG_LR))

    def render(self, text, *, index=1, size=76, spacing=0, line_spacing=0, flags=8, advance_mode=2):
        self.heap = self.initial_heap
        obj = bytearray(256)
        struct.pack_into('<Q', obj, 24, self.manager)
        struct.pack_into('<4I', obj, 32, flags, index, 7, advance_mode)
        struct.pack_into('<2i', obj, 48, spacing, line_spacing)
        struct.pack_into('<2f', obj, 56, 1, 1)
        struct.pack_into('<f', obj, 76, 0.5)
        struct.pack_into('<I', obj, 80, size)
        struct.pack_into('<f', obj, 100, 1)
        self.cpu.mem_write(self.object, bytes(obj))
        self.cpu.mem_write(self.source, text.encode('utf-8') + b'\x00')
        result = self.invoke(908368, [self.object, self.source])
        nodes = struct.unpack('<Q', self.cpu.mem_read(self.object, 8))[0]
        count = struct.unpack('<I', self.cpu.mem_read(self.object + 16, 4))[0]
        assert count < 10000
        glyphs = []
        for i in range(count):
            raw = bytes(self.cpu.mem_read(nodes + i * 80, 80))
            key, length = struct.unpack_from('<II', raw, 68)
            char = key.to_bytes(length, 'big').decode('utf-8')
            x, y = struct.unpack_from('<2f', raw, 40)
            half, scale = (struct.unpack_from('<f', raw, 24)[0], struct.unpack_from('<f', raw, 32)[0])
            glyphs.append({'char': char, 'x': x, 'y': y, 'left': x - half * scale, 'right': x + half * scale})
        return {'input': text, 'result': result, 'glyphs': glyphs, 'glyph_count': count, 'bounds': list(struct.unpack('<4f', self.cpu.mem_read(self.object + 104, 16)))}

def main():
    core = NativeCore()
    results = [core.render(text) for text in ('少女王子物語夢愛希望', '少女#n王子', '少女\n王子', '', '少#Color[7]女')]
    report = {'source_flat_sha256': sha((WORK / 'main.flat').read_bytes()), 'results': results, 'stub_counts': dict(core.stub_counts), 'imports': {hex(k): v for k, v in core.imports.items()}, 'runtime_tested': False}
    dump('native_analysis/core_probe.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
