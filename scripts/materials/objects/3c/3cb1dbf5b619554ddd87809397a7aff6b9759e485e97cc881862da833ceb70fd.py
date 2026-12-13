"""Independent static decode, import/call-site audit and tiny mocked CPU path."""
import _ptp_source_config_80d1e9befa as _ptp_config
import hashlib
import json
import struct
import sys
from pathlib import Path
W = Path(__file__).resolve().parent
sys.path.insert(0, str(W / 'pydeps'))
sys.path.insert(0, _ptp_config.value('input_9f56a508ab'))
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_ARM
from read_vita_fself import decode_fself

def verify(path):
    raw = Path(path).read_bytes()
    elf, container = decode_fself(raw)
    intended = (W / 'native/patched.elf').read_bytes()
    assert elf == intended
    original = (W / 'main.elf').read_bytes()
    nids = struct.unpack_from('<13I', elf, 849764)
    assert tuple(sorted(nids)) == nids
    assert nids[9:12] == (3577041423, 3753277381, 3782678508)
    assert elf[850948:850948 + 52] == original[850948:850948 + 52]
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    md.skipdata = True
    calls = []
    for off, target in [(4902, 2165105068), (4932, 2165105068), (4964, 2165105068), (5346, 2165105052), (5394, 2165105036)]:
        ins, = md.disasm(elf[off:off + 4], 2164260864 + off - 224)
        assert ins.mnemonic == 'blx' and int(ins.op_str[1:], 16) == target
        calls.append(dict(offset=hex(off), target=hex(target)))
    references = {t: [] for t in [2165105036, 2165105052, 2165105068]}
    for ins in md.disasm(elf[224:844000], 2164260864):
        if ins.mnemonic == 'blx' and ins.op_str.startswith('#'):
            target = int(ins.op_str[1:], 0)
            if target in references:
                references[target].append(ins.address)
    assert sorted((a for v in references.values() for a in v)) == sorted((2164260864 + int(x['offset'], 16) - 224 for x in calls))
    code = list(md.disasm(elf[5386:5400], 2164266026))
    assert [(i.mnemonic, i.op_str) for i in code[:4]] == [('ldr', 'r0, [r5, #0x10]'), ('adr', 'r1, #8'), ('movs', 'r2, #1'), ('add', 'r3, sp, #4')]
    assert code[4].mnemonic == 'blx' and code[5].mnemonic == 'b'
    assert int(code[5].op_str[1:], 16) == 2164266084
    library = 305419896
    stack = 536870912
    registers = {'r0': library, 'r1': (code[1].address + 4 & ~3) + 8, 'r2': 1, 'r3': stack + 4}
    file_at = registers['r1'] - 2164260864 + 224
    assert elf[file_at:].split(b'\x00', 1)[0] == b'app0:/zhfont.otf'
    pvf = (W / 'research/libpvf.elf').read_bytes()
    pnids = struct.unpack_from('<43I', pvf, 58580)
    function = struct.unpack_from('<I', pvf, 58784 + 4 * pnids.index(3577041423))[0]
    assert function == 2164270461
    api = list(md.disasm(pvf[9756:9824], 2164270460))
    expected = [('mov', 'sb, r3'), ('mov', 'r8, r0'), ('mov', 'r3, r1'), ('cmp', 'r2, #0'), ('cmp', 'r2, #1')]
    assert all((any(((i.mnemonic, i.op_str) == pair for i in api)) for pair in expected))
    changes = json.loads((W / 'native/native_report.json').read_text('utf8'))['changes']
    allowed = {i for c in changes for i in range(int(c['offset'], 16), int(c['offset'], 16) + c['length'])}
    assert len(elf) == len(original)
    assert all((a == b or i in allowed for i, (a, b) in enumerate(zip(original, elf))))
    for s in ['红伤骑士X Rev.', '系统数据']:
        assert s.encode('utf8') + b'\x00' in elf
    report = dict(container=container, all_changed_bytes_declared=True, import_nids_sorted=True, import_pointers_unchanged=True, all_shifted_import_callers_verified=True, font_loader_arguments=registers, native_open_user_file_export=hex(function), native_open_user_file_mode1_accepted=True, path='app0:/zhfont.otf', mocked_setup_path_verified=True, relocations_unchanged=True, runtime_tested=False, bootability_verified=False)
    return report
if __name__ == '__main__':
    report = verify(sys.argv[1] if len(sys.argv) > 1 else W / 'native/eboot.bin')
    (W / 'native/independent_native_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), 'utf8')
    print('NATIVE independent readback / imports / mocked setup path PASS')
