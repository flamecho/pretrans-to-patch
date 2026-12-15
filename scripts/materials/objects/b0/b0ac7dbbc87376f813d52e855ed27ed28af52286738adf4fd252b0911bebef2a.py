"""Title-specific, read-only CPU check of all six Sullyland buffer call sites.

Addresses and the 0x100 IPS/source bias are verified for the archived build only.
The buffer allocator and libc helpers are stubbed; message preparation executes.
No game or emulator application is launched. No GPU pixels are simulated.
"""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import hashlib
import gzip
import json
import struct
import sys
import zipfile
from pathlib import Path
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm64_const import UC_ARM64_REG_LR, UC_ARM64_REG_PC, UC_ARM64_REG_SP, UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_W0, UC_ARM64_REG_W1
SKILL = Path(_ptp_config.value('input_8011fffa26'))
sys.path.insert(0, str(SKILL / 'scripts'))
from _lib.ips_patch import apply_ips, parse_ips
WORK = Path(_ptp_config.value('input_a88e54afd5'))
REPORT = Path(_ptp_config.value('input_ccae22d5cc'))
BASE = 1048576
TEXT = 1073741824
STACK = 1342177280
RETURN = 1610612736
SITES = (229024, 364216, 372940, 397764, 397944, 489040)
OUTPUT_DIR = Path(_ptp_config.value('input_46d242bd17'))
FINAL = OUTPUT_DIR / '[NS-JP]Sullyland Nursery Rhyme_v1.0.7_简体中文字体与文字显示修复_20261204.zip'
OLD = OUTPUT_DIR / '[NS-JP]Sullyland Nursery Rhyme_v1.0.6_简体中文原生软换行与v1.0.1字库_霞鹜文楷_20261204.zip'

def c_string(emu: Uc, address: int) -> bytes:
    result = bytearray()
    for index in range(32768):
        value = emu.mem_read(address + index, 1)[0]
        if value == 0:
            return bytes(result)
        result.append(value)
    raise AssertionError('Unterminated test input')

def run_entry(image: bytes, site: int, text: bytes) -> tuple[bytes, dict]:
    emu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    emu.mem_map(BASE, len(image) + 4095 & ~4095)
    emu.mem_write(BASE, image)
    emu.mem_map(TEXT, 65536)
    emu.mem_write(TEXT, text + b'\x00')
    emu.mem_map(STACK, 131072)
    emu.mem_map(RETURN, 4096)
    emu.reg_write(UC_ARM64_REG_SP, STACK + 98304)
    emu.reg_write(UC_ARM64_REG_LR, RETURN)
    emu.reg_write(UC_ARM64_REG_X0, TEXT)
    emu.reg_write(UC_ARM64_REG_W1, 4096)
    calls = {'buffer_allocator_stub': 0, 'marker_preprocessor': 0, 'width_wrap_body': 0, 'returned_to_callsite': False}

    def hook(uc: Uc, address: int, _size: int, _data: object) -> None:
        if address == BASE + site + 4:
            calls['returned_to_callsite'] = True
            uc.emu_stop()
        elif address == BASE + 232464:
            calls['buffer_allocator_stub'] += 1
            uc.reg_write(UC_ARM64_REG_W0, 0)
            uc.reg_write(UC_ARM64_REG_PC, uc.reg_read(UC_ARM64_REG_LR))
        elif address == BASE + 2640420:
            calls['marker_preprocessor'] += 1
        elif address == BASE + 2640848:
            calls['width_wrap_body'] += 1
        elif address == BASE + 2636704:
            left = uc.reg_read(UC_ARM64_REG_X0)
            right = uc.reg_read(UC_ARM64_REG_X1)
            count = uc.reg_read(UC_ARM64_REG_X2) & 4294967295
            equal = bytes(uc.mem_read(left, count)) == bytes(uc.mem_read(right, count))
            uc.reg_write(UC_ARM64_REG_W0, 0 if equal else 1)
            uc.reg_write(UC_ARM64_REG_PC, uc.reg_read(UC_ARM64_REG_LR))
        elif address == BASE + 2636592:
            uc.reg_write(UC_ARM64_REG_W0, len(c_string(uc, uc.reg_read(UC_ARM64_REG_X0))))
            uc.reg_write(UC_ARM64_REG_PC, uc.reg_read(UC_ARM64_REG_LR))
    emu.hook_add(UC_HOOK_CODE, hook)
    emu.emu_start(BASE + site, RETURN + 4, count=2000000)
    if not calls['returned_to_callsite']:
        raise AssertionError((hex(site), 'Native entry did not return'))
    return (c_string(emu, TEXT), calls)

def main() -> None:
    source = (REPORT / 'source-cache' / 'native' / 'main_original.bin').read_bytes()
    plan_path = WORK / 'layout_v102' / 'wrap_plan.json'
    if plan_path.is_file():
        plan = json.loads(plan_path.read_text(encoding='utf-8'))
    else:
        archived_plan = SKILL / 'project-cases/sullyland-ns-20261205/evidence/workspace/layout_v102/wrap_plan.json.gz'
        plan = json.loads(gzip.decompress(archived_plan.read_bytes()).decode('utf-8'))
    sample_rows = [next((row for row in plan['plans'] if row['file'] == '050.DAT' and row['offset'] == x)) for x in (1032784, 1033076, 1033380)]
    samples = [(hex(row['offset']), row['wrapped']) for row in sample_rows]
    samples += [('marked-no-break', '#W25[]「你好。」#WEnd[]'), ('unmarked', '「你好。」'), ('native-control-prefix', '#Color[3]#W25[]「你好，#n再见。」#WEnd[]')]
    results = []
    for release, is_final in ((OLD, False), (FINAL, True)):
        with zipfile.ZipFile(release) as package:
            if package.testzip() is not None:
                raise AssertionError('ZIP CRC failure')
            patch = package.read(next((name for name in package.namelist() if name.endswith('.ips'))))
        image = apply_ips(source, parse_ips(patch), source_offset_bias=256)
        for site in SITES:
            for selector, text in samples:
                actual, calls = run_entry(image, site, text.encode('utf-8'))
                expected = text.replace('#W25[]', '').replace('#WEnd[]', '').replace('#n', '\n') if is_final else text
                if actual != expected.encode('utf-8'):
                    raise AssertionError((release.name, hex(site), selector, actual, expected))
                if calls['buffer_allocator_stub'] != 1 or calls['width_wrap_body'] != 0:
                    raise AssertionError((release.name, hex(site), selector, calls))
                if calls['marker_preprocessor'] != int(is_final):
                    raise AssertionError((release.name, hex(site), selector, calls))
                results.append({'release': 'v1.0.7' if is_final else 'v1.0.6-negative-control', 'call_site': hex(site), 'sample': selector, 'calls': calls, 'output_sha256': hashlib.sha256(actual).hexdigest(), 'output_matches_expected': True})
    report = {'status': 'PASS', 'method': 'execute each real BL instruction through wrapper/marker preprocessing and return; allocation/libc stubs only', 'original_image_sha256': hashlib.sha256(source).hexdigest(), 'source_offset_bias_title_specific': '0x100', 'entry_calls_exercised': 6, 'samples_per_entry_per_release': len(samples), 'positive_cases': 36, 'faulty_negative_control_cases': 36, 'results': results, 'limits': 'prepared-buffer output only; no game, loader activation or GPU simulation; synthetic control prefix is a byte-preservation check', 'runtime_tested': False}
    (REPORT / 'accepted-entry-cpu-verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({key: value for key, value in report.items() if key != 'results'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
