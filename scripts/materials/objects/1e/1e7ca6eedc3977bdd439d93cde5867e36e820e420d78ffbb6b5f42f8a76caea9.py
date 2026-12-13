"""CPU execution of original line/grid consumers, using verified FNT advances."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json
import re
import struct
import time
from hyakki_intake import WORK, REPORT, save_json, progress, sha256
from hyakki_native_cpu import NativeCPU
from hyakki_encoding import encode, decode
from hyakki_layout import metric, TAG, NAME
from unicorn import UC_HOOK_CODE
from unicorn.mips_const import UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_V0, UC_MIPS_REG_PC, UC_MIPS_REG_RA

class NativeGrid:

    def __init__(self):
        self.image = (WORK / 'build/encoding_stage.elf').read_bytes()[192:]
        self.cpu = NativeCPU(self.image)
        self.grid = self.cpu.alloc(96)
        self.records = self.cpu.alloc(200 * 12)
        self.objects = self.cpu.alloc(200 * 64)
        self.text = self.cpu.alloc(4096)

        def ret(uc, value=0):
            uc.reg_write(UC_MIPS_REG_V0, value)
            uc.reg_write(UC_MIPS_REG_PC, uc.reg_read(UC_MIPS_REG_RA))

        def measure(uc, address, size, user):
            raw = self.cpu.read_c(uc.reg_read(UC_MIPS_REG_A1))
            cp = ord(decode(raw, self.image))
            nominal = {1: 12, 2: 11, 3: 14, 4: 21, 5: 28}[uc.reg_read(UC_MIPS_REG_A2)]
            ret(uc, metric(nominal, cp))
        self.cpu.uc.hook_add(UC_HOOK_CODE, measure, begin=74928, end=74928)
        for address in (114168, 114140):
            self.cpu.uc.hook_add(UC_HOOK_CODE, lambda uc, a, s, u: ret(uc), begin=address, end=address)
        self.reset(328, 28)

    def reset(self, width, hanging):
        c, g = (self.cpu, self.grid)
        c.uc.mem_write(g, b'\x00' * 96)
        records = bytearray(200 * 12)
        for i in range(200):
            struct.pack_into('<I', records, i * 12, self.objects + i * 64)
        c.uc.mem_write(self.records, bytes(records))
        for offset, value in {0: self.records, 16: 50, 20: 4, 48: width, 52: 68, 56: hanging, 60: 200}.items():
            c.write_word(g + offset, value)
        c.uc.mem_write(g + 76, b'\x01')

    def add(self, text, selector):
        raw = encode(text)
        assert len(raw) < 4095
        self.cpu.uc.mem_write(self.text, raw + b'\x00')
        self.cpu.call(288308, self.grid, self.text, 0, selector)

    def result(self):
        rows = []
        for y in range(4):
            line = []
            for x in range(50):
                record = bytes(self.cpu.uc.mem_read(self.records + 12 * (y * 50 + x), 12))
                if record[4] == 0:
                    break
                line.append(decode(record[4:6].split(b'\x00')[0], self.image))
            if line:
                rows.append(''.join(line))
        return (rows, self.cpu.word(self.grid + 36), bool(self.cpu.uc.mem_read(self.grid + 80, 1)[0]))

def main():
    engine = NativeGrid()
    for nominal, handle in ((11, 2), (14, 3), (21, 4), (28, 5)):
        assert engine.cpu.call(353668, 0, nominal) == handle
    engine.reset(356, 0)
    regression = '明天是人类学校的休息日。\n就算装饰得再花哨也不会被人类发现。'
    engine.add(regression, 1)
    assert engine.result()[0] == regression.split('\n')
    engine.reset(328, 28)
    engine.add('甲' * 100, 1)
    _, _, overflow = engine.result()
    assert overflow, 'Negative control: native overflow should be observed'
    engine.reset(328, 28)
    engine.add('甲\n忧', 1)
    assert engine.result()[0] == ['甲', '忧']
    rows = [json.loads(line) for line in (REPORT / 'translation_layout_working.jsonl').read_text(encoding='utf-8').splitlines()]
    checked = []
    last = time.monotonic()
    for row in rows:
        if row['kind'] != 'message':
            continue
        engine.reset(row['width'], row['hanging_allowance'])
        text = row['wrapped'].replace(NAME, '忧' * 7)
        cursor, selector = (0, 1)
        for m in TAG.finditer(text):
            if m.start() > cursor:
                engine.add(text[cursor:m.start()], selector)
            selector = 1 if m.group() == '[/f]' else {'100': 1, '150': 2, '200': 3}[m.group(1)]
            cursor = m.end()
        if cursor < len(text):
            engine.add(text[cursor:], selector)
        actual, height, overflow = engine.result()
        expected = [re.sub('\\[/?f[^\\]]*\\]', '', line) for line in text.split('\n')]
        assert actual == expected and (not overflow), (row['identity'], actual, expected, height, overflow)
        checked.append({'identity': row['identity'], 'lines': len(actual), 'native_height': height})
        if len(checked) % 3000 == 0:
            print('Native grid', len(checked), '/', 28359, flush=True)
        if time.monotonic() - last > 150:
            progress(f'原生字符网格CPU排版核验{len(checked)}/28359页，姓名按7字展开；检查实际行数与溢出标志。')
            last = time.monotonic()
    save_json(REPORT / 'native_layout_cpu_proof.json', {'message_pages': len(checked), 'consumer': 'original 0x46634/0x45BD4/0x45E58; graphics object setters no-op; metric callback uses maximum signed advance from native-verified approved FNT faces', 'all_visible_characters_and_lines_exact': True, 'dynamic_name_stress_characters': 7, 'overflow_negative_control_observed': True, 'layout_file_sha256': sha256((REPORT / 'translation_layout_working.jsonl').read_bytes()), 'pages': checked, 'runtime_tested': False})
    progress('28359页正文经原生字符网格CPU执行核验，7字姓名下实际字符/行数完全一致，无原生溢出标志；超长负例能触发溢出。')
if __name__ == '__main__':
    main()
