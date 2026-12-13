"""Read-only native/string/frame evidence before this title's font approval.

The historical adapter's fixed rodata bounds belong to another executable.
This inspection uses the current NSO's validated segment ranges instead.
No script, font, IPS or release is written by this module.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
import re
import struct
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM
from inspect_fonts import adapter
from project import WORK, REPORT, load, save, progress, digest

def native_strings(native, segments):
    records = []
    for segment in segments:
        if segment['index'] != 1:
            continue
        start = segment['memory']
        stop = start + segment['bytes']
        cursor = start
        while cursor < stop:
            end = native.find(b'\x00', cursor, stop)
            if end < 0:
                break
            raw = native[cursor:end]
            if 1 < len(raw) <= 4096:
                text = adapter.decode_native_bytes(raw)
                if re.search('[\\u3040-\\u30ff\\u3400-\\u9fff]', text):
                    records.append({'offset': cursor, 'offset_hex': hex(cursor), 'source': text, 'raw_hex': raw.hex(), 'bytes': len(raw), 'contains_non_utf8_byte_tokens': any((983040 <= ord(c) <= 983295 for c in text)), 'status': 'candidate; display consumer not yet classified'})
            cursor = end + 1
    return records

def constant_at(instructions, ordinal, slot, visited=None):
    visited = set() if visited is None else set(visited)
    if (ordinal, slot) in visited:
        return {'value': None, 'reason': 'cyclic slot assignment'}
    visited.add((ordinal, slot))
    for index in range(ordinal - 1, -1, -1):
        off, opcode, _, ident, args = instructions[index]
        if not args or args[0] != (2, slot):
            continue
        if opcode == 37 and len(args) == 2:
            kind, value = args[1]
            if kind == 1:
                return {'value': int.from_bytes(bytes.fromhex(value), 'little', signed=True), 'assignment_ordinal': index, 'assignment_offset': off}
            if kind == 2:
                parent = constant_at(instructions, index, value, visited)
                return {**parent, 'copy_assignment_ordinal': index, 'copy_slot': value}
        return {'value': None, 'reason': 'nearest write requires control-flow or arithmetic evaluation', 'nearest_write_ordinal': index, 'opcode': hex(opcode), 'args': args}
    return {'value': None, 'reason': 'no preceding local assignment'}

def main():
    intake = load(WORK / 'intake.json')
    native = (WORK / 'original/main.flat').read_bytes()
    assert digest(native) == intake['main']['flat_sha256']
    strings = native_strings(native, intake['main']['segments'])
    save(WORK / 'native-string-candidates.json', strings)
    frames = []
    controls = Counter()
    opcodes = Counter()
    _, scripts = adapter.load_scripts(WORK / 'original')
    for name, (_, raw, instructions) in scripts.items():
        for ordinal, row in enumerate(instructions):
            off, opcode, _, ident, args = row
            opcodes[hex(opcode)] += 1
            if opcode == 80:
                frames.append({'script': name, 'ordinal': ordinal, 'id': ident, 'offset': off, 'argument_slots': [value for kind, value in args], 'preceding_assignments': [constant_at(instructions, ordinal, value) if kind == 2 else {'value': None} for kind, value in args], 'interpretation': 'source argument evidence; native consumer still requires confirmation'})
            if opcode in (90, 252, 240) and args and (args[0][0] == 3):
                for token in re.findall('\\\\[A-Za-z]', args[0][1]):
                    controls[token] += 1
    normal = [frame for frame in frames if frame['script'] == 'INIT']
    assert len(normal) == 1
    assert [row['value'] for row in normal[0]['preceding_assignments']] == [290, 74, 870, 256]
    save(WORK / 'frame-resolved-source-evidence.json', frames)
    code_size = intake['main']['segments'][0]['bytes']
    data = next((s for s in intake['main']['segments'] if s['index'] == 2))
    leads = []
    for at in range(data['memory'], data['memory'] + data['bytes'] - 312 * 4, 4):
        values = struct.unpack_from('<' + 'I' * 312, native, at)
        if not all((0 < value < code_size and value % 4 == 0 for value in values)):
            continue
        if len(set(values)) < 150:
            continue
        leads.append({'table': hex(at), 'opcode_50': hex(values[80]), 'first_twelve': [hex(v) for v in values[:12]]})
    md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
    evidence = []
    for row in leads:
        entry = int(row['opcode_50'], 16)
        instructions = list(md.disasm(native[entry:entry + 560], entry))
        if sum((i.mnemonic == 'bl' for i in instructions[:28])) != 4:
            continue
        row['status'] = 'candidate table; verify opcode dispatch xrefs before using'
        evidence.append(row)
        lines = [f"TABLE {row['table']} opcode50 {row['opcode_50']}"]
        lines.extend((f'{i.address:08x} {i.mnemonic:8} {i.op_str}' for i in instructions))
        (REPORT / f'原生文本框候选_{entry:x}.txt').write_text('\n'.join(lines) + '\n', 'utf-8')
    save(REPORT / '预览阶段_原生文字与文本框盘点.json', {'native_sha256': digest(native), 'rodata_bounds': [hex(intake['main']['segments'][1]['memory']), hex(intake['main']['segments'][1]['memory'] + intake['main']['segments'][1]['bytes'])], 'native_string_candidates': len(strings), 'candidate_note': 'Includes data/debug/internal leads; not an established untranslated visible-string count.', 'script_count': len(scripts), 'display_control_counts': dict(controls), 'normal_frame_source': normal[0], 'all_frame_sources': frames, 'native_dispatch_leads': evidence, 'source_opcode_counts': dict(opcodes), 'preview_approval': 'pending', 'full_patch_built': False, 'runtime_tested': False})
    progress(f'继续完成预览前只读检查：按本作rodata范围盘点{len(strings)}个原生文字候选；INIT普通文本框参数为290、74、870、256，尚不把相邻作品的原生行距和处理地址当成本作结论。字体预览待确认，未制作完整字库或新补丁。')
    print({'native_candidates': len(strings), 'normal_frame_source': [290, 74, 870, 256], 'dispatch_candidates': evidence, 'preview_approval': 'pending', 'full_patch_built': False})
if __name__ == '__main__':
    main()
