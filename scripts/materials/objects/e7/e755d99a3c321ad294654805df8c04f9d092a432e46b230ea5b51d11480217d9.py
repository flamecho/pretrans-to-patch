"""Read-only, title-specific script and executable display coverage audit."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK / 'pydeps'))
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
from yox_codec import opcode_arities, read_script
from intake import REPORT

def elf_sections(data):
    assert data[:7] == b'\x7fELF\x01\x01\x01'
    offset = struct.unpack_from('<I', data, 32)[0]
    entry_size, count, name_index = struct.unpack_from('<3H', data, 46)
    entries = [struct.unpack_from('<10I', data, offset + i * entry_size) for i in range(count)]
    names = data[entries[name_index][4]:entries[name_index][4] + entries[name_index][5]]
    return [{'name': names[e[0]:].split(b'\x00', 1)[0].decode('ascii'), 'type': e[1], 'flags': e[2], 'va': e[3], 'offset': e[4], 'size': e[5]} for e in entries]

def main():
    arities = opcode_arities()
    summary = []
    for path in (WORK / 'source/image/SCRIPT').rglob('*.SCE'):
        data = path.read_bytes()
        if struct.unpack_from('<I', data, 4)[0] != 268435456:
            continue
        parsed = read_script(data, arities)
        starts = {c['offset'] for c in parsed['instructions']} | {parsed['code_size']}
        branches = [a for c in parsed['instructions'] for a in c['args'] if a['kind'] == 16]
        assert all((a['value'] in starts for a in branches)), str(path)
        for x in parsed['string_refs']:
            assert x['value'] == 0 or data[32 + parsed['code_size'] + x['value'] - 1] == 0
        summary.append({'path': path.relative_to(WORK).as_posix(), 'sha256': hashlib.sha256(data).hexdigest(), 'code_size': parsed['code_size'], 'pool_size': parsed['pool_size'], 'instructions': len(parsed['instructions']), 'branches': len(branches), 'references': len(parsed['string_refs']), 'messages': sum((x['role'] == 'message' for x in parsed['string_refs']))})
    proof = {'status': 'PASS', 'scripts': summary, 'ordinary_scripts': len(summary), 'instructions': sum((s['instructions'] for s in summary)), 'branches': sum((s['branches'] for s in summary)), 'messages': sum((s['messages'] for s in summary)), 'arity_evidence': 'EBOOT native handlers 0x618A8..0x63348; message registered at 0x5BF74', 'special_cases': {'0x0f': 'delegates one argument to 0x61FD8', '0x12..0x17': 'two typed operands and a branch target', '0x18': 'one variable plus four typed branch targets (0x62438)', '0x1b': 'three operands (0x63348)', '0x3f': 'one type-0x40 message-pool offset'}, 'runtime_tested': False}
    (REPORT / 'YOX严格解析核验.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2), 'utf-8')
    elf = (WORK / 'source/EBOOT.ELF').read_bytes()
    sections = elf_sections(elf)
    (WORK / 'elf_sections.json').write_text(json.dumps(sections, indent=2), 'utf-8')
    text_section = next((s for s in sections if s['name'] == '.text'))
    md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
    md.skipdata = True
    registers = {}
    references = collections.defaultdict(list)
    for ins in md.disasm(elf[text_section['offset']:text_section['offset'] + text_section['size']], text_section['va']):
        f = ins.op_str.replace('$', '').replace(',', ' ').split()
        if ins.mnemonic == 'lui':
            registers[f[0]] = (int(f[1], 0) << 16, ins.address)
        elif ins.mnemonic in ('addiu', 'ori'):
            source = registers.get(f[1])
            if source and ins.address - source[1] <= 100:
                value = (source[0] + int(f[2], 0) if ins.mnemonic == 'addiu' else source[0] | int(f[2], 0)) & 4294967295
                references[value].append(ins.address)
    strings = []
    for section in sections:
        if section['type'] != 1 or section['flags'] & 4:
            continue
        raw = elf[section['offset']:section['offset'] + section['size']]
        start = 0
        for piece in raw.split(b'\x00'):
            for encoding in ('cp932', 'utf-8'):
                try:
                    value = piece.decode(encoding)
                except UnicodeDecodeError:
                    continue
                if not re.search('[\\u3040-\\u30ff\\u4e00-\\u9fff]', value) or any((ord(c) < 32 and c not in '\t\r\n' for c in value)):
                    continue
                va = section['va'] + start
                strings.append({'section': section['name'], 'va': va, 'file_offset': section['offset'] + start, 'byte_length': len(piece), 'encoding': encoding, 'text': value, 'direct_xrefs': references.get(va, [])})
            start += len(piece) + 1
    (WORK / 'elf_text_candidates.json').write_text(json.dumps(strings, ensure_ascii=False, indent=2), 'utf-8')
    (WORK / 'elf_text_candidates.txt').write_text('\n'.join((f"{i}\t{s['file_offset']:08X}\t{s['encoding']}\t{s['text']!r}\txrefs={s['direct_xrefs']}" for i, s in enumerate(strings))), 'utf-8')
    print({k: v for k, v in proof.items() if k not in ('scripts', 'special_cases')})
    print('ELF display candidates', len(strings))
if __name__ == '__main__':
    main()
