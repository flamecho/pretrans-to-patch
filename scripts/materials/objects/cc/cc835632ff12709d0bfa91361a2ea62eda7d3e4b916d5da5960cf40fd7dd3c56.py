"""Actual recovered x86 font functions + explicitly bounded host GDI adapters.

No game process or original executable is launched. Only the isolated font,
bitmap and downsampling functions run in Unicorn; Win32 GDI draws into private
memory bitmaps. This is static font evidence, not a game runtime test.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2defc25e90 as _ptp_config
from pathlib import Path
from collections import Counter
import ctypes as C
from ctypes import wintypes as W
import hashlib
import json
import struct
import sys
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK))
from intake_grimmdc import REPORT, save, progress
sys.path.insert(0, _ptp_config.value('input_4d4772a830'))
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_BLOCK
from unicorn.x86_const import UC_X86_REG_ESP, UC_X86_REG_EIP, UC_X86_REG_EAX, UC_X86_REG_EFLAGS
from PIL import Image, ImageDraw, ImageFont
G = C.WinDLL('gdi32', use_last_error=True)
PTR = C.c_void_p
INT = C.c_int32
UINT = C.c_uint32
BOOL = C.c_int32
HANDLE = C.c_void_p

def api(name, restype, *argtypes):
    fn = getattr(G, name)
    fn.restype = restype
    fn.argtypes = list(argtypes)
    return fn
add_font = api('AddFontResourceExW', INT, W.LPCWSTR, UINT, PTR)
remove_font = api('RemoveFontResourceExW', BOOL, W.LPCWSTR, UINT, PTR)
create_font = api('CreateFontIndirectW', HANDLE, PTR)
get_object = api('GetObjectW', INT, HANDLE, INT, PTR)
create_dc = api('CreateCompatibleDC', HANDLE, HANDLE)
select_object = api('SelectObject', HANDLE, HANDLE, HANDLE)
delete_dc = api('DeleteDC', BOOL, HANDLE)
delete_object = api('DeleteObject', BOOL, HANDLE)
get_extent = api('GetTextExtentPoint32W', BOOL, HANDLE, W.LPCWSTR, INT, PTR)
get_metrics = api('GetTextMetricsW', BOOL, HANDLE, PTR)
create_dib = api('CreateDIBSection', HANDLE, HANDLE, PTR, UINT, PTR, HANDLE, UINT)
get_dibits = api('GetDIBits', INT, HANDLE, HANDLE, UINT, UINT, PTR, PTR, UINT)
stretch_dibits = api('StretchDIBits', INT, HANDLE, INT, INT, INT, INT, INT, INT, INT, INT, PTR, PTR, UINT, UINT)
text_out = api('TextOutW', BOOL, HANDLE, INT, INT, W.LPCWSTR, INT)
set_color = api('SetTextColor', UINT, HANDLE, UINT)
set_background = api('SetBkColor', UINT, HANDLE, UINT)
get_face = api('GetTextFaceW', INT, HANDLE, INT, W.LPWSTR)
get_indices = api('GetGlyphIndicesW', UINT, HANDLE, W.LPCWSTR, INT, PTR, UINT)
flush = api('GdiFlush', BOOL)

class BITMAP(C.Structure):
    _fields_ = [('type', INT), ('width', INT), ('height', INT), ('width_bytes', INT), ('planes', C.c_uint16), ('bits_pixel', C.c_uint16), ('bits', PTR)]

class NativeFonts:

    def __init__(self):
        self.uc = Uc(UC_ARCH_X86, UC_MODE_32)
        self.uc.mem_map(4194304, 20971520)
        self.uc.mem_write(4194304, (WORK / 'static-image-progress.bin').read_bytes())
        self.uc.mem_map(50331648, 2097152)
        self.uc.mem_map(67108864, 1048576)
        self.uc.mem_map(83886080, 67108864)
        self.uc.mem_write(51445760, bytes.fromhex('83ec10 d93c24 668b0424 660d000c 6689442402 d96c2402 df7c2408 d92c24 8b442408 8b54240c 83c410 c3'))
        self.heap = 83886080
        self.handles = {}
        self.kinds = {}
        self.reverse = {}
        self.dibs = {}
        self.calls = Counter()
        self.selected_faces = []
        self.font_log = []
        self.operations = {}
        rows = json.loads((REPORT / 'native-recovered-imports.json').read_text(encoding='utf8'))
        for index, row in enumerate(rows):
            address = 50331648 + index * 16
            self.operations[address] = row['symbol']
            self.uc.mem_write(int(row['iat'], 16), struct.pack('<I', address))
        self.uc.hook_add(UC_HOOK_BLOCK, self.hook, begin=50331648, end=50397183)
        self.uc.hook_add(UC_HOOK_BLOCK, self.hook, begin=4373552, end=4373552)
        self.uc.hook_add(UC_HOOK_BLOCK, self.hook, begin=4373600, end=4373600)
        self.chosen_face = None

    def allocate(self, size):
        pointer = self.heap
        self.heap = pointer + size + 31 & ~31
        assert self.heap < 150994944
        self.uc.mem_write(pointer, b'\x00' * size)
        return pointer

    def u32(self, p):
        return struct.unpack('<I', self.uc.mem_read(p, 4))[0]

    def text(self, p, count=None):
        if count is None:
            count = 0
            while bytes(self.uc.mem_read(p + 2 * count, 2)) != b'\x00\x00':
                count += 1
                assert count < 10000
        return bytes(self.uc.mem_read(p, count * 2)).decode('utf-16-le')

    def wrap_handle(self, real, kind):
        real = int(real or 0)
        if not real:
            return 0
        if real in self.reverse:
            return self.reverse[real]
        fake = 65536 + len(self.handles) * 4
        self.handles[fake] = real
        self.kinds[fake] = kind
        self.reverse[real] = fake
        return fake

    def handle(self, fake):
        return self.handles[fake] if fake else None

    def ret(self, value, argc=0, cdecl=False):
        sp = self.uc.reg_read(UC_X86_REG_ESP)
        self.uc.reg_write(UC_X86_REG_EAX, int(value or 0) & 4294967295)
        self.uc.reg_write(UC_X86_REG_EIP, self.u32(sp))
        self.uc.reg_write(UC_X86_REG_ESP, sp + 4 + (0 if cdecl else argc * 4))

    def buffer(self, pointer, count):
        return C.create_string_buffer(bytes(self.uc.mem_read(pointer, count)), count)

    def sync_dibs(self):
        flush()
        for fake, (real_ptr, virtual_ptr, size) in self.dibs.items():
            self.uc.mem_write(virtual_ptr, C.string_at(real_ptr, size))

    def hook(self, uc, address, size, context):
        if address == 4373552:
            encoded = self.chosen_face.encode('utf-16-le') + b'\x00\x00'
            uc.mem_write(51380224, encoded)
            self.ret(51380224, cdecl=True)
            return
        if address == 4373600:
            self.ret(0, cdecl=True)
            return
        symbol = self.operations[address]
        sp = uc.reg_read(UC_X86_REG_ESP)
        a = [self.u32(sp + 4 + 4 * i) for i in range(13)]
        self.calls[symbol] += 1
        if symbol == '_ftol':
            uc.reg_write(UC_X86_REG_EIP, 51445760)
        elif symbol == 'CreateFontIndirectW':
            raw = bytes(uc.mem_read(a[0], 92))
            lf = C.create_string_buffer(raw)
            real = create_font(lf)
            assert real
            name = raw[28:].decode('utf-16-le').split('\x00')[0]
            self.font_log.append({'height': struct.unpack_from('<i', raw)[0], 'weight': struct.unpack_from('<i', raw, 16)[0], 'charset': raw[23], 'quality': raw[26], 'face': name})
            self.ret(self.wrap_handle(real, 'font'), 1)
        elif symbol == 'CreateCompatibleDC':
            self.ret(self.wrap_handle(create_dc(self.handle(a[0])), 'dc'), 1)
        elif symbol == 'SelectObject':
            result = select_object(self.handle(a[0]), self.handle(a[1]))
            if self.kinds.get(a[1]) == 'font':
                name = C.create_unicode_buffer(128)
                assert get_face(self.handle(a[0]), 128, name)
                self.selected_faces.append(name.value)
            self.ret(self.wrap_handle(result, 'stock'), 2)
        elif symbol == 'GetTextMetricsW':
            buf = C.create_string_buffer(60)
            result = get_metrics(self.handle(a[0]), buf)
            assert result
            uc.mem_write(a[1], buf.raw)
            self.ret(result, 2)
        elif symbol == 'GetTextExtentPoint32W':
            buf = C.create_string_buffer(8)
            result = get_extent(self.handle(a[0]), self.text(a[1], a[2]), a[2], buf)
            assert result
            uc.mem_write(a[3], buf.raw)
            self.ret(result, 4)
        elif symbol == 'GetObjectW':
            if a[1] == 92:
                buf = C.create_string_buffer(92)
                result = get_object(self.handle(a[0]), 92, buf)
                assert result == 92
                uc.mem_write(a[2], buf.raw)
                self.ret(92, 3)
            elif a[1] == 84:
                bitmap = BITMAP()
                assert get_object(self.handle(a[0]), C.sizeof(bitmap), C.byref(bitmap))
                self.sync_dibs()
                native_bits = self.dibs[a[0]][1]
                data = struct.pack('<4iHHI', bitmap.type, bitmap.width, bitmap.height, bitmap.width_bytes, bitmap.planes, bitmap.bits_pixel, native_bits)
                uc.mem_write(a[2], data + b'\x00' * 60)
                self.ret(84, 3)
            else:
                raise ValueError(('Unexpected GetObject size', a[1]))
        elif symbol == 'CreateDIBSection':
            info = self.buffer(a[1], 40)
            out = PTR()
            real = create_dib(self.handle(a[0]), info, a[2], C.byref(out), None, 0)
            assert real and out.value
            width, height = struct.unpack_from('<ii', info.raw, 4)
            bpp = struct.unpack_from('<H', info.raw, 14)[0]
            length = (width * bpp + 31) // 32 * 4 * abs(height)
            pointer = self.allocate(length)
            C.memset(out.value, 0, length)
            fake = self.wrap_handle(real, 'bitmap')
            self.dibs[fake] = (out.value, pointer, length)
            uc.mem_write(a[3], struct.pack('<I', pointer))
            self.ret(fake, 6)
        elif symbol in ('SetTextColor', 'SetBkColor'):
            fn = set_color if symbol == 'SetTextColor' else set_background
            self.ret(fn(self.handle(a[0]), a[1]), 2)
        elif symbol == 'TextOutW':
            signed = lambda x: C.c_int32(x).value
            result = text_out(self.handle(a[0]), signed(a[1]), signed(a[2]), self.text(a[3], a[4]), a[4])
            assert result
            self.sync_dibs()
            self.ret(result, 5)
        elif symbol == 'GetDIBits':
            info = self.buffer(a[5], 40)
            width, height = struct.unpack_from('<ii', info.raw, 4)
            bpp = struct.unpack_from('<H', info.raw, 14)[0]
            length = (width * bpp + 31) // 32 * 4 * abs(height)
            pixels = C.create_string_buffer(length)
            result = get_dibits(self.handle(a[0]), self.handle(a[1]), a[2], a[3], pixels, info, a[6])
            assert result == a[3], (result, a)
            uc.mem_write(a[4], pixels.raw)
            uc.mem_write(a[5], info.raw)
            self.ret(result, 7)
        elif symbol == 'StretchDIBits':
            info = self.buffer(a[10], 40)
            width, height = struct.unpack_from('<ii', info.raw, 4)
            bpp = struct.unpack_from('<H', info.raw, 14)[0]
            length = (width * bpp + 31) // 32 * 4 * abs(height)
            pixels = self.buffer(a[9], length)
            coords = [C.c_int32(x).value for x in a[1:9]]
            result = stretch_dibits(self.handle(a[0]), *coords, pixels, info, a[11], a[12])
            assert result != -1
            self.sync_dibs()
            self.ret(result, 13)
        elif symbol == 'DeleteDC':
            self.ret(delete_dc(self.handle(a[0])), 1)
        elif symbol == 'DeleteObject':
            result = delete_object(self.handle(a[0]))
            self.dibs.pop(a[0], None)
            self.ret(result, 1)
        elif symbol in ('malloc', '_malloc'):
            self.ret(self.allocate(a[0]), cdecl=True)
        elif symbol in ('free', '_free'):
            self.ret(0, cdecl=True)
        elif symbol in ('wcslen', '_wcslen'):
            self.ret(len(self.text(a[0])), cdecl=True)
        elif symbol in ('wcscpy', '_wcscpy'):
            value = self.text(a[1]).encode('utf-16-le') + b'\x00\x00'
            uc.mem_write(a[0], value)
            self.ret(a[0], cdecl=True)
        else:
            raise ValueError(('Unmodeled native font dependency', symbol, [hex(x) for x in a]))

    def call(self, address, *arguments):
        stack = 68153344
        self.uc.mem_write(stack, struct.pack('<' + 'I' * (len(arguments) + 1), 50397168, *arguments))
        self.uc.reg_write(UC_X86_REG_ESP, stack)
        self.uc.reg_write(UC_X86_REG_EFLAGS, 514)
        self.uc.emu_start(address, 50397168, timeout=10000000, count=30000000)
        assert self.uc.reg_read(UC_X86_REG_EIP) == 50397168
        return self.uc.reg_read(UC_X86_REG_EAX)

    def font(self, face, size):
        self.chosen_face = face
        return self.call(4373712, 0, size)

    def render(self, face, size, text):
        self.heap = 83886080
        font = self.font(face, size)
        start = len(self.font_log)
        pointer = self.allocate(len(text.encode('utf-16-le')) + 2)
        self.uc.mem_write(pointer, text.encode('utf-16-le') + b'\x00\x00')
        bitmap = self.call(4650352, font, pointer, len(text))
        assert bitmap
        mask = self.call(4651152, bitmap)
        width, height = struct.unpack('<2h', self.uc.mem_read(mask, 4))
        assert 0 < width < 2048 and 0 < height < 256, (width, height)
        pixels = bytes(self.uc.mem_read(mask + 4, width * height))
        edge = self.call(4651072, width + 2, height + 2)
        for x, y in [(0, 1), (2, 1), (1, 0), (1, 2)]:
            self.call(4651296, edge, x, y, mask)
        edge_pixels = bytes(self.uc.mem_read(edge + 4, (width + 2) * (height + 2)))
        self.call(self.operations_address('DeleteObject'), bitmap)
        self.call(self.operations_address('DeleteObject'), font)
        return (Image.frombytes('L', (width, height), pixels), Image.frombytes('L', (width + 2, height + 2), edge_pixels), {'font_creation': self.font_log[start:], 'native_bitmap': [width, height], 'sha256': hashlib.sha256(pixels).hexdigest(), 'native_edge_sha256': hashlib.sha256(edge_pixels).hexdigest(), 'faces_selected': self.selected_faces[-4:]})

    def operations_address(self, name):
        return next((address for address, symbol in self.operations.items() if symbol == name))

def main():
    candidate = WORK / 'font-previews-v2/GrimmDC-Sans-Sample.otf'
    assert add_font(str(candidate), 16, None) > 0
    try:
        native = NativeFonts()
        sample = '少女世界物語運命夢愛'
        assert len(sample) == 10
        source_chars = set((REPORT / 'original-visible-body-characters.txt').read_text(encoding='utf8'))
        assert set(sample) <= source_chars, set(sample) - source_chars
        outputs = WORK / 'font-previews-v2'
        outputs.mkdir(exist_ok=True)
        evidence = []
        for face in ['ＭＳ ゴシック', 'ＭＳ Ｐゴシック', 'GrimmDC Sans Sample']:
            for size in [16, 20, 24, 29]:
                mask, edge, audit = native.render(face, size, sample)
                slug = {'ＭＳ ゴシック': 'original-body', 'ＭＳ Ｐゴシック': 'original-system', 'GrimmDC Sans Sample': 'candidate-sans'}[face]
                path = outputs / f'{slug}-{size}.png'
                mask.save(path)
                edge.save(outputs / f'{slug}-{size}-edge.png')
                if face == 'GrimmDC Sans Sample':
                    assert audit['native_bitmap'] == [10 * size, size]
                    assert audit['faces_selected'][-1] == face, audit
                evidence.append({'face': face, 'size': size, 'sample': sample, 'path': str(path), **audit})
                print(json.dumps(evidence[-1], ensure_ascii=False), flush=True)
        diagnostic_text = '「少女世界……」Aa0123456789，。！？——'
        for face, slug in [('ＭＳ ゴシック', 'original-body'), ('ＭＳ Ｐゴシック', 'original-system'), ('GrimmDC Sans Sample', 'candidate-sans')]:
            mask, edge, audit = native.render(face, 20, diagnostic_text)
            path = outputs / f'{slug}-diagnostic.png'
            mask.save(path)
            edge.save(outputs / f'{slug}-diagnostic-edge.png')
            evidence.append({'face': face, 'size': 20, 'sample': diagnostic_text, 'path': str(path), 'diagnostic': True, **audit})
        save(REPORT / 'native-font-preview-raster-evidence.json', {'method': 'Recovered native x86 42bcd0/51f000/46f570/46f890 with GDI-only host adapters', 'game_launched': False, 'runtime_tested': False, 'samples': evidence, 'native_api_counts': dict(native.calls)})
        progress(_ptp_config.value('text_data_6b68024523'))
    finally:
        assert remove_font(str(candidate), 16, None)
if __name__ == '__main__':
    main()
