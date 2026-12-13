"""Exercise the native popup parser, its glyph geometry, and the patched anchor on ARM64."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import re
import struct
from unicorn import UC_HOOK_CODE
from unicorn.arm64_const import UC_ARM64_REG_D0, UC_ARM64_REG_LR, UC_ARM64_REG_PC, UC_ARM64_REG_S0, UC_ARM64_REG_S1, UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X5, UC_ARM64_REG_X8, UC_ARM64_REG_X20, UC_ARM64_REG_X22
from mouju_prompt_center import DIARY_END, DIARY_TITLE, MARKER, STARTUP
from verify_mouju_display import FontCPU
from verify_mouju_memo_native import cstr

def f32(number):
    return struct.unpack('<I', struct.pack('<f', number))[0]

class PromptCPU(FontCPU):

    def found(self, machine, address, size, userdata):
        entry = machine.reg_read(UC_ARM64_REG_X22)
        index, remainder = divmod(entry - self.raw - self.table, 8)
        assert index >= 0 and (not remainder)
        self.write(machine.reg_read(UC_ARM64_REG_X20), '<I', index)
        machine.reg_write(UC_ARM64_REG_X8, 0)
        machine.reg_write(UC_ARM64_REG_PC, 1273768)

    def prepare(self, blob):
        self.load(blob)
        self.context = self.state + 196608
        self.object = self.state + 262144
        self.window = self.state + 266240
        self.input = self.state + 270336
        self.output = self.state + 294912
        self.write(3197600, '<Q', self.window)
        self.write(3198880, '<Q', self.context)
        for index in range(3):
            self.write(self.context + 56 * index, '<I12xQ', 1, self.state)
        for address in (1174480, 2352704, 2352832, 2352848, 2352880, 2352896, 2352928, 2352960, 2353136, 853824):
            self.machine.hook_add(UC_HOOK_CODE, self.service, begin=address, end=address)
        self.call(1128656, self.context, 2525541, 1128880)
        self.call(1128656, self.context, 2537415, 1130048)

    def write(self, at, fmt, *values):
        self.machine.mem_write(at, struct.pack(fmt, *values))

    def read(self, at, fmt):
        return struct.unpack(fmt, self.machine.mem_read(at, struct.calcsize(fmt)))

    def service(self, machine, address, size, userdata):
        dest, source, length = (machine.reg_read(reg) for reg in (UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2))
        result = dest
        if address == 1174480:
            assert dest < 163840
            result = self.output
        elif address == 2352832:
            machine.mem_write(dest, bytes([source & 255]) * length)
        elif address == 2352848:
            machine.mem_write(dest, bytes(machine.mem_read(source, length)))
        elif address == 2352704:
            machine.mem_write(dest, cstr(machine, source) + b'\x00')
        elif address in (2352880, 2352960):
            limit = length if address == 2352960 else 256
            result = int(cstr(machine, dest, limit) != cstr(machine, source, limit))
        elif address == 2352896:
            result = len(cstr(machine, dest))
        elif address in (2352928, 2353136):
            token = re.match(b'[+-]?\\d+(?:\\.\\d+)?', cstr(machine, dest, 30))[0]
            if address == 2353136:
                machine.reg_write(UC_ARM64_REG_D0, struct.unpack('<Q', struct.pack('<d', float(token)))[0])
            else:
                result = int(token)
        else:
            self.anchor = struct.unpack('<f', struct.pack('<I', machine.reg_read(UC_ARM64_REG_S0)))[0]
        machine.reg_write(UC_ARM64_REG_X0, result & 18446744073709551615)
        machine.reg_write(UC_ARM64_REG_PC, machine.reg_read(UC_ARM64_REG_LR))

    def paint(self, text, left, width, inset):
        machine = self.machine
        machine.mem_write(self.object, bytes(256))
        machine.mem_write(self.window, bytes(368))
        self.write(self.object + 24, '<Q', self.context)
        self.write(self.window, '<H10s', 1, b'fixture\x00')
        self.write(self.window + 34, '<H', 9999)
        self.write(self.window + 48, '<4f', left, 120, inset, 10)
        self.write(self.window + 68, '<f', width)
        self.write(self.window + 304, '<Q', self.object)
        machine.mem_write(self.input, text.encode('utf-8') + b'\x00')
        machine.reg_write(UC_ARM64_REG_X5, 39)
        machine.reg_write(UC_ARM64_REG_S0, f32(0))
        machine.reg_write(UC_ARM64_REG_S1, f32(1))
        self.anchor = None
        self.call(1010224, self.window + 2, self.input, 7, 65535)
        count, = self.read(self.object + 16, '<I')
        glyphs = [self.read(self.output + 80 * index + 16, '<8f') for index in range(count)]
        lines = {}
        for start, _, end, _, scale, _, center, height in glyphs:
            lines.setdefault(round(height, 3), []).append((center + scale * start, center + scale * end))
        return (self.anchor, [[min((start for start, _ in group)), max((end for _, end in group))] for group in lines.values()], count)

def verify_prompts(original, patched, strings, fonts):
    font = (fonts / 'msgfont.ffu').read_bytes()
    before, after = (PromptCPU(original), PromptCPU(patched))
    for cpu in (before, after):
        cpu.prepare(font)
    max_offset, line_count = (0, 0)
    for address, text in strings.items():
        if address == DIARY_END:
            continue
        if address == DIARY_TITLE:
            text += '１４８９年７月××日' + strings[DIARY_END]
        width = 0 if address in STARTUP else 300
        anchor, lines, count = after.paint(text, 142, width, 28)
        contents = [line for line in re.sub('#[A-Za-z]+\\[[^\\]]*\\]', '', text).split('#n') if line]
        assert len(lines) == len(contents) and count == sum(map(len, contents)), (hex(address), text, lines, count)
        assert anchor == (292 if width else 320), (hex(address), anchor)
        for low, high in lines:
            offset = abs((low + high) / 2)
            assert offset <= 1.01, (hex(address), low, high)
            max_offset = max(max_offset, offset)
        line_count += len(lines)
    unmarked = '#Scale[0.9]普通文字#n第二行'
    assert before.paint(unmarked, 142, 300, 28) == after.paint(unmarked, 142, 300, 28)
    assert before.paint(unmarked, 142, 0, 28) == after.paint(unmarked, 142, 0, 28)
    assert after.paint(MARKER + '换个位置', 61, 242, 5)[0] == 182
    return dict(native_path='0xf6a30 -> 0x1150d0 -> 0x114aa0 -> 0x114380', verified_strings=len(strings) - 1, verified_lines=line_count, max_glyph_box_center_offset=max_offset, unmarked_anchor_and_glyphs_unchanged=True, runtime_tested=False)
