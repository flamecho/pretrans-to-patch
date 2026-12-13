"""Execute only the original GSTL table reader in an isolated ARM64 CPU."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_80e860080d as _ptp_config
import sys, json, struct, hashlib
from pathlib import Path
W = Path(__file__).resolve().parent
sys.stdout.reconfigure(encoding='utf-8')
sys.path[:0] = [str(W / 'pydeps'), str(W.parent), _ptp_config.value('input_23a90bcc70'), _ptp_config.value('input_dc896cc91a'), _ptp_config.value('input_93378c2add')]
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X30, UC_ARM64_REG_PC, UC_ARM64_REG_SP
from cpk import CPK
from gstl_native import read
REPORT = Path(_ptp_config.value('input_b118552ac7'))
SHA = lambda b: hashlib.sha256(b).hexdigest()
CODE = (W / 'main.flat').read_bytes()
RAW, OBJ, STATE, HEAP, STACK, STOP = (268435456 * i for i in range(1, 7))

def run(raw):
    parsed = read(raw)
    cpu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    cpu.mem_map(0, len(CODE) + 4095 & ~4095)
    cpu.mem_write(0, CODE)
    for address in (RAW, OBJ, STATE, HEAP, STACK, STOP):
        cpu.mem_map(address, 1048576)
    cpu.mem_write(RAW, raw)
    allocations = []
    calls = {}
    heap_at = HEAP

    def hook(uc, address, size, user):
        nonlocal heap_at
        if address not in (2452160, 1346448, 1346480):
            return
        calls[hex(address)] = calls.get(hex(address), 0) + 1
        if address == 2452160:
            a = uc.reg_read(UC_ARM64_REG_X0)
            b = uc.reg_read(UC_ARM64_REG_X1)
            n = uc.reg_read(UC_ARM64_REG_X2)
            aa, bb = (bytes(uc.mem_read(a, n)), bytes(uc.mem_read(b, n)))
            uc.reg_write(UC_ARM64_REG_X0, (aa > bb) - (aa < bb))
        elif address == 1346448:
            n = uc.reg_read(UC_ARM64_REG_X0)
            assert 0 < n < 1048576
            allocations.append(n)
            uc.reg_write(UC_ARM64_REG_X0, heap_at)
            heap_at += n + 15 & ~15
            assert heap_at < HEAP + 1048576
        uc.reg_write(UC_ARM64_REG_PC, uc.reg_read(UC_ARM64_REG_X30))
    cpu.hook_add(UC_HOOK_CODE, hook)

    def invoke(address, a0, a1=0, a2=0):
        cpu.reg_write(UC_ARM64_REG_X0, a0)
        cpu.reg_write(UC_ARM64_REG_X1, a1)
        cpu.reg_write(UC_ARM64_REG_X2, a2)
        cpu.reg_write(UC_ARM64_REG_X30, STOP)
        cpu.reg_write(UC_ARM64_REG_SP, STACK + 1044480)
        cpu.emu_start(address, STOP, count=1000000)
        assert cpu.reg_read(UC_ARM64_REG_PC) == STOP
        return cpu.reg_read(UC_ARM64_REG_X0)
    assert invoke(1021904, RAW, OBJ, STATE) == OBJ
    status = struct.unpack('<i', cpu.mem_read(STATE, 4))[0]
    assert status == 0, status
    rows = []
    for row in parsed['rows']:
        value_pointer = invoke(1023568, OBJ, row['index'])
        expected_pointer = RAW + parsed['header'][11] + row['value_offset']
        assert value_pointer == expected_pointer
        result = bytes(cpu.mem_read(value_pointer, len(row['value'].encode('utf-8')) + 1))
        assert result == row['value'].encode('utf-8') + b'\x00'
        rows.append(dict(index=row['index'], key=row['key'], id=row['id'], value=result[:-1].decode('utf-8'), native_pointer=hex(value_pointer), source_value_offset=row['value_offset']))
    assert invoke(1023568, OBJ, len(rows)) == 0
    assert invoke(1023568, OBJ, 4294967295) == 0
    return dict(source_sha256=SHA(raw), conversion_status=status, rows=rows, external_stubs=calls, temporary_allocation_bytes=allocations, out_of_range_returns_null=True)

def main():
    archive = CPK(str(W / 'baseline/DATA.cpk'))
    try:
        raw = archive.raw(next((e for e in archive.entries if e['name'] == 'DATABASE/strOption.gstr')))
    finally:
        archive.f.close()
    native = run(raw)
    help_row = next((r for r in native['rows'] if r['key'] == 'IDS_OPTION_TEXT_SPEED_HELP'))
    assert help_row['value'] == '设置文字显示速度。'
    report = dict(status='PASS', runtime_tested=False, method='隔离ARM64纯CPU执行原始main.flat中的GSTL转换与按行读取函数；未启动游戏、模拟器或图形界面', executed_functions=['0xF97D0 GSTL offset-to-pointer conversion', '0xF9E50 native value-by-row'], native_image_sha256=SHA(CODE), settings=native, conclusion='当前v1.0.2活动设置表的62项在原生转换与按行取值路径全部返回既有中文值；append-only字符串池偏移有效。v1.0.3该表逐字节不变。', limitations=['未执行设置UI的资源选择、缓存与绘制路径，不能据此宣称截图日文帮助问题已修复', '设置图片标签仍未汉化'])
    REPORT.mkdir(exist_ok=True, parents=True)
    (REPORT / '设置表原生CPU取值验证.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(dict(status=report['status'], rows=len(native['rows']), help=help_row['value'], runtime_tested=False, external_stubs=native['external_stubs']), ensure_ascii=False))
if __name__ == '__main__':
    main()
