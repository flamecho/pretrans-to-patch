"""Stage three small source-locked IL/ARM changes for the bounded-font prototype.

No method, metadata row, GOT record, initializer or relocation is added. No game
directory is written. The candidate is not a release until separately verified.
"""
import _ptp_source_config_c2377310ae as _ptp_config
from pathlib import Path
from copy import deepcopy
import json
import struct
import subprocess
import sys
import re
ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), _ptp_config.value('input_d561946933'), _ptp_config.value('input_f208b411a3')]
from empty_common import *
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM
SDK = Path(_ptp_config.value('input_7aa3bf0b8d'))
OUT = ROOT / 'render_pair_v1'
TAG_BASE = 1 / 1024
TAG_STEP = 1 / 8589934592

def assemble(name, address, source):
    path = OUT / (name + '.s')
    path.write_text('.syntax unified\n.arm\n.fpu neon\n.text\n' + source + '\n', 'utf8')
    obj, elf, binary = (path.with_suffix(s) for s in ('.o', '.elf', '.bin'))
    commands = [[str(SDK / 'arm-vita-eabi-as.exe'), '-o', str(obj), str(path)], [str(SDK / 'arm-vita-eabi-ld.exe'), '-Ttext=' + hex(address), '-e', hex(address), '-o', str(elf), str(obj)], [str(SDK / 'arm-vita-eabi-objcopy.exe'), '-O', 'binary', '-j', '.text', str(elf), str(binary)]]
    for command in commands:
        result = subprocess.run(command, text=True, encoding='utf8', capture_output=True)
        if result.returncode:
            raise RuntimeError(result.stderr)
    return binary.read_bytes()

def encode_il(nodes, final_size):
    positions = {}
    at = 0
    for node in nodes:
        positions[node[0]] = at
        at += len(node[1]) if len(node) == 2 else 2
    assert at <= final_size
    output = bytearray()
    for node in nodes:
        if len(node) == 2:
            output += node[1]
        else:
            delta = positions[node[2]] - len(output) - 2
            assert -128 <= delta <= 127
            output += bytes([node[1], delta & 255])
    output += b'\x00' * (final_size - len(output))
    return bytes(output)

def position_il(body, instructions):
    nodes = []
    for n, ins in enumerate(instructions):
        start = ins['offset']
        end = instructions[n + 1]['offset'] if n + 1 < len(instructions) else len(body)
        raw = body[start:end]
        if start == 40:
            assert raw == b'"\x00\x00\x00\x00'
            raw = b'"' + struct.pack('<f', TAG_BASE) + b'\x06k"' + struct.pack('<f', TAG_STEP) + b'ZX'
        if 56 <= raw[0] <= 68:
            assert len(raw) == 5
            dest = end + int.from_bytes(raw[1:], 'little', signed=True)
            nodes.append([start, raw[0] - 13, dest])
        else:
            nodes.append([start, raw])
    return encode_il(nodes, len(body))

def sorting_il(body):
    get = body[27:32]
    update = body[45:50]
    set_order = body[50:55]
    assert get[0] == 40 and update[0] == set_order[0] == 111
    nodes = [['start', body[:10] + b'\n\x06'], ['device', 45, 'valid'], ['early', b'*'], ['valid', b'\x18\x0b'], ['begin', 43, 'check'], ['loop', b'\x02\x07'], ['is_zero', 44, 'zero'], ['reverse', b'\x19\x07Y'], ['join', 43, 'have'], ['zero', b'\x16'], ['have', get + b'%'], ['missing', 44, 'pop'], ['draw', b'\x06' + update + set_order], ['skip', 43, 'next'], ['pop', b'&'], ['next', b'\x07\x17Y\x0b'], ['check', b'\x07\x16'], ['again', 47, 'loop'], ['return', b'*']]
    return encode_il(nodes, len(body))

def native_methods(label, original, records):
    disassembler = Cs(CS_ARCH_ARM, CS_MODE_ARM)
    result = {}
    for record in records:
        a, b = (record['native_start'], record['native_end'])
        result[record['token']] = list(disassembler.disasm(original[a:b], a))
    return result

def build_one(label, row, staged):
    assert sha(Path(staged['package'])) == staged['sha256']
    with zipfile.ZipFile(staged['package']) as z:
        prefix = f"app/{row['title_id']}/"
        dll = z.read(prefix + RUNTIME[1])
        self_data = z.read(prefix + RUNTIME[2])
    native, proof = decode_fself(self_data)
    source_native = row['original_elf'].read_bytes()
    original_dll = (row['source'] / RUNTIME[1]).read_bytes()
    meta = Metadata(dll)
    records = json.loads((ROOT / (label + '_render_methods.json')).read_text('utf8'))
    relevant = []
    for sig in ['::CreateText(System.Boolean,System.Boolean,', '::SetPosition(System.Single,System.Single)', '::SetSortingOrder()']:
        selected = [r for r in records if r['owner'] == 'mv_Unity.mvUnityTextDeco' and sig in r['signature']]
        assert len(selected) == 1
        relevant.append(selected[0])
    original_code = native_methods(label, source_native, relevant)
    output_dll, output_native = (bytearray(dll), bytearray(native))
    changes = []
    for record in relevant:
        token = record['token']
        method = meta.method(token)
        a, b = (record['native_start'], record['native_end'])
        assert native[a:b] == source_native[a:b]
        assert dll[method['header']:method['end']] == original_dll[method['header']:method['end']]
        body = dll[method['body']:method['end']]
        native_ranges = []
        if record['name'] == 'CreateText':
            changed_il = bytearray(body)
            sites = [i['offset'] for i in record['instructions'] if i['op'] == 'ldc.r4' and i['operand'] == '-1']
            assert len(sites) == 2
            for site in sites:
                assert changed_il[site:site + 5] == b'"' + struct.pack('<f', -1)
                changed_il[site + 1:site + 5] = struct.pack('<f', 0)
            needle = struct.pack('<f', -1)
            hits = [off for off in range(a, b - 3, 4) if native[off:off + 4] == needle]
            assert len(hits) == 2
            for off in hits:
                output_native[off:off + 4] = b'\x00' * 4
                native_ranges.append([off, off + 4])
        elif record['name'] == 'SetPosition':
            changed_il = position_il(body, record['instructions'])
            instructions = original_code[token]
            hits = []
            for n, ins in enumerate(instructions):
                if ins.mnemonic == 'vldr' and ins.op_str == 's4, [pc]':
                    address = ins.address
                    if native[address + 8:address + 12] == b'\x00' * 4 and instructions[n + 3].mnemonic == 'vcvt.f64.f32' and (instructions[n + 4].op_str == 'r0, r1'):
                        hits.append(address)
            assert len(hits) == 1
            address = hits[0]
            patch = assemble(label + '_position_tag', address, '\nmovw r3, #0\nmovt r3, #0x3a80\norr r3, r3, r6\nvmov s4, r3\nvcvt.f64.f32 d2, s4\n')
            assert len(patch) == 20
            output_native[address:address + 20] = patch
            native_ranges.append([address, address + 20])
        else:
            changed_il = sorting_il(body)
            instructions = original_code[token]
            starts = [i.address for i in instructions if i.mnemonic == 'mov' and i.op_str == 'r6, #2']
            epilogs = [i.address for i in instructions if i.mnemonic == 'add' and i.op_str == 'sp, fp, #0xc']
            assert len(starts) == len(epilogs) == 1
            start, end = (starts[0], epilogs[0])
            calls = [int(i.op_str[1:], 16) for i in instructions if i.mnemonic == 'bl']
            get_method = next((r for r in records if r['name'] == 'Get_mvUnityText'))['native_start']
            assert calls.count(get_method) == 2
            actual = [t for t in calls if t != get_method]
            updates = [i for i in instructions if i.address > start and i.address < end and (i.mnemonic == 'bl')]
            targets = [int(i.op_str[1:], 16) for i in updates if int(i.op_str[1:], 16) != get_method]
            assert len(targets) == 2
            update, set_order = targets
            tail = f'\n.equ text_get, {get_method:#x}\n.equ update_order, {update:#x}\n.equ set_order, {set_order:#x}\nmov r6, #2\nb check\nloop:\nmov r0, r7\nmov r1, r6\ncmp r6, #0\nrsbne r1, r6, #3\nbl text_get\ncmp r0, #0\nbeq next\nstr r0, [fp]\nmov r0, r5\nbl update_order\nmov r1, r0\nldr r0, [fp]\nbl set_order\nnext:\nsub r6, r6, #1\ncheck:\ncmp r6, #0\nbge loop\n'
            patch = assemble(label + '_sorting_tail', start, tail)
            assert len(patch) <= end - start
            patch += struct.pack('<I', 3785359360) * ((end - start - len(patch)) // 4)
            assert len(patch) == end - start
            output_native[start:end] = patch
            native_ranges.append([start, end])
        assert len(changed_il) == len(body)
        output_dll[method['body']:method['end']] = changed_il
        changes.append(dict(token=token, signature=record['signature'], il_range=[method['body'], method['end']], native_ranges=native_ranges, native_method_range=[a, b], original_il=body.hex(), modified_il=bytes(changed_il).hex()))
    require_only_ranges(dll, output_dll, [c['il_range'] for c in changes])
    allowed_native = [p for c in changes for p in c['native_ranges']]
    require_only_ranges(native, output_native, allowed_native)
    title = OUT / label
    title.mkdir(exist_ok=True)
    (title / 'Assembly-CSharp.dll').write_bytes(output_dll)
    (title / 'MonoAssembliesPSP2.elf').write_bytes(output_native)
    report = dict(label=label, title_id=row['title_id'], baseline=staged, source_dll_sha256=sha(dll), source_native_sha256=sha(native), dll_sha256=sha(bytes(output_dll)), native_sha256=sha(bytes(output_native)), changes=changes, metadata_layout_and_mvid_unchanged=True, got_and_initializer_tables_unchanged=True, relocation_records_unchanged=True, default_name_correction_retained=True, runtime_tested=False, prototype_not_installable=True, release_produced=False)
    save(title / 'plan.json', report)
    log(label.upper() + ' 三方法IL/ARM原型已分开暂存：不加方法/GOT/初始化记录；保持空默认名。尚未封包、发布或安装。')

def main():
    OUT.mkdir(exist_ok=True)
    staged = json.loads((WORK / 'staged-releases.json').read_text('utf8'))
    for label, row in TITLES.items():
        build_one(label, row, next((r for r in staged if r['label'] == label)))
if __name__ == '__main__':
    main()
