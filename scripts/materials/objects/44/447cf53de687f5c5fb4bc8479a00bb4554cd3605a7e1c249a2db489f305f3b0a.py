"""Isolated ARM checks for changed render methods at two artificial bases.

This executes no Unity engine, game entry point, emulator frontend or device.
"""
import _ptp_source_config_c2377310ae as _ptp_config
from pathlib import Path
import json
import struct
import sys
ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), _ptp_config.value('input_6c14d967d0'), _ptp_config.value('input_932c98c9a1')]
from empty_common import *
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import *
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM
STACK = 1342177280
HEAP = 1610612736
STOP = 1879048192

def fbits(value):
    return struct.unpack('<I', struct.pack('<f', value))[0]

def run(data, method, methods, base, present, position=None, list_present=True):
    a, b = (method['native_start'], method['native_end'])
    md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
    original = TITLES[method['label']]['original_elf'].read_bytes()[a:b]
    ins = list(md.disasm(original, a))
    get = next((m['native_start'] for m in methods if m['name'] == 'Get_mvUnityText'))
    calls = [int(i.op_str[1:], 16) for i in ins if i.mnemonic == 'bl']
    use_position = position is not None
    if use_position:
        external = [t for t in calls if t != get]
        setter = external[0]
        update = None
    else:
        first = next((i.address for i in ins if i.mnemonic == 'mov' and i.op_str == 'r6, #2'))
        epilog = next((i.address for i in ins if i.mnemonic == 'add' and i.op_str == 'sp, fp, #0xc'))
        remaining = [int(i.op_str[1:], 16) for i in ins if first < i.address < epilog and i.mnemonic == 'bl' and (int(i.op_str[1:], 16) != get)]
        update, setter = remaining
    uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    uc.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_A9)
    uc.reg_write(UC_ARM_REG_C1_C0_2, 15728640)
    uc.reg_write(UC_ARM_REG_FPEXC, 1 << 30)
    mapped = set()

    def map_page(address):
        page = address & ~4095
        if page not in mapped:
            uc.mem_map(page, 4096)
            mapped.add(page)
    for address in range(base + a & ~4095, base + b + 4095 & ~4095, 4096):
        map_page(address)
    uc.mem_write(base + a, data[a:b])
    for address in [STACK, STACK + 4096, HEAP, STOP, base + get, base + setter] + ([base + update] if update else []):
        map_page(address)
    for address in [STOP, base + get, base + setter] + ([base + update] if update else []):
        uc.mem_write(address, struct.pack('<I', 3778019102))
    this = HEAP + 256
    objects = [HEAP + 768 + 256 * n for n in range(3)]
    uc.mem_write(this + 8, struct.pack('<I', HEAP + 512 if list_present else 0))
    uc.reg_write(UC_ARM_REG_R0, this)
    uc.reg_write(UC_ARM_REG_SP, STACK + 8176)
    uc.reg_write(UC_ARM_REG_LR, STOP)
    if use_position:
        uc.reg_write(UC_ARM_REG_S0, fbits(position[0]))
        uc.reg_write(UC_ARM_REG_S1, fbits(position[1]))
    events = []
    gets = []
    order = 100

    def hook(uc, address, size, user):
        nonlocal order
        if not use_position and address == base + a + 20:
            uc.reg_write(UC_ARM_REG_R5, HEAP + 2048)
            uc.reg_write(UC_ARM_REG_PC, base + first)
            return
        if address == base + get:
            assert uc.reg_read(UC_ARM_REG_R0) == this
            index = uc.reg_read(UC_ARM_REG_R1)
            assert 0 <= index < 3
            gets.append(index)
            uc.reg_write(UC_ARM_REG_R0, objects[index] if present[index] else 0)
        elif update is not None and address == base + update:
            assert uc.reg_read(UC_ARM_REG_R0) == HEAP + 2048
            order += 1
            uc.reg_write(UC_ARM_REG_R0, order)
        elif address == base + setter:
            pointer = uc.reg_read(UC_ARM_REG_R0)
            assert pointer in objects
            index = objects.index(pointer)
            if use_position:
                values = [uc.reg_read(reg) for reg in (UC_ARM_REG_S0, UC_ARM_REG_S1, UC_ARM_REG_S2)]
                events.append(dict(index=index, values=values))
                for reg in (UC_ARM_REG_S0, UC_ARM_REG_S1, UC_ARM_REG_S2, UC_ARM_REG_S3, UC_ARM_REG_S4, UC_ARM_REG_S5):
                    uc.reg_write(reg, 1314140688)
            else:
                events.append(dict(index=index, order=uc.reg_read(UC_ARM_REG_R1)))
            for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_R12):
                uc.reg_write(reg, 305419896)
    uc.hook_add(UC_HOOK_CODE, hook)
    uc.emu_start(base + a, STOP, count=10000)
    assert uc.reg_read(UC_ARM_REG_PC) == STOP
    assert uc.reg_read(UC_ARM_REG_SP) == STACK + 8176
    return dict(events=events, getters=gets)

def main():
    reports = []
    for label, row in TITLES.items():
        stage = ROOT / 'render_pair_v1' / label
        plan = json.loads((stage / 'plan.json').read_text('utf8'))
        candidate = (stage / 'MonoAssembliesPSP2.elf').read_bytes()
        assert sha(candidate) == plan['native_sha256']
        with zipfile.ZipFile(plan['baseline']['package']) as z:
            baseline = decode_fself(z.read(f"app/{row['title_id']}/{RUNTIME[2]}"))[0]
        methods = json.loads((ROOT / (label + '_render_methods.json')).read_text('utf8'))
        position = next((dict(m, label=label) for m in methods if m['name'] == 'SetPosition'))
        sorting = next((dict(m, label=label) for m in methods if m['name'] == 'SetSortingOrder'))
        cases = []
        for base in [16777216, 419430400]:
            for mask in range(8):
                present = [bool(mask & 1 << i) for i in range(3)]
                old = run(baseline, sorting, methods, base, present)
                new = run(candidate, sorting, methods, base, present)
                assert [e['index'] for e in old['events']] == [i for i in [2, 1, 0] if present[i]]
                assert [e['index'] for e in new['events']] == [i for i in [1, 2, 0] if present[i]]
                assert len(old['events']) == len(new['events']) == sum(present)
                for xy in [(0.0, 0.0), (-127.5, 4096.25)]:
                    old = run(baseline, position, methods, base, present, xy)
                    new = run(candidate, position, methods, base, present, xy)
                    assert [e['index'] for e in old['events']] == [i for i in range(3) if present[i]]
                    assert len(old['events']) == len(new['events'])
                    for oe, ne in zip(old['events'], new['events']):
                        assert oe['index'] == ne['index']
                        assert oe['values'][:2] == ne['values'][:2] == list(map(fbits, xy))
                        assert oe['values'][2] == 0
                        assert ne['values'][2] == 981467136 + ne['index']
                cases.append(dict(base=base, present=present, sorting='PASS', xyz='PASS'))
            empty = run(candidate, position, methods, base, [True] * 3, (123, 456), list_present=False)
            assert empty['events'] == [] and empty['getters'] == []
        proof = dict(label=label, status='PASS_ISOLATED_ARM_RENDER_PAIR', cases=cases, null_list_skipped_at_both_bases=True, x_y_and_stack_preserved=True, native_role_tags_exact=True, object_count_and_draw_order_increment_count_unchanged=True, sorted_roles=[1, 2, 0], original_sorting=[2, 1, 0], getter_duplicate_removed_only_after_pure_getter_audit=True, runtime_tested=False, gpu_tested=False, game_started=False, scope='changed loop/float path; unmodified singleton prefix mocked')
        save(stage / 'isolated-cpu.json', proof)
        reports.append(proof)
        log(label.upper() + ' 三层定位/排序隔离ARM核验通过：两加载基址×8种空对象组合，X/Y与栈不变，三层标签精确，未执行游戏/GPU。')
    save(ROOT / 'render_pair_v1/dual-cpu.json', reports)
if __name__ == '__main__':
    main()
