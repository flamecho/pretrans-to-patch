"""Record Wind-specific ELF tables, text candidates and font/name consumers."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import hashlib
import json
import re
import struct
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from resume_intake import WORK, REPORT, save, progress
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN

def main():
    raw = (WORK / 'original/EBOOT.elf').read_bytes()
    assert raw[:4] == b'\x7fELF'
    phoff, shoff = struct.unpack_from('<II', raw, 28)
    phsize, phnum, shsize, shnum, string_index = struct.unpack_from('<5H', raw, 42)
    ph = [struct.unpack_from('<8I', raw, phoff + i * phsize) for i in range(phnum)]
    sections = [struct.unpack_from('<10I', raw, shoff + i * shsize) for i in range(shnum)]
    names_section = sections[string_index]
    names = raw[names_section[4]:names_section[4] + names_section[5]]
    named = {}
    for i, section in enumerate(sections):
        label = names[section[0]:].split(b'\x00')[0].decode('ascii') if section[0] < len(names) else ''
        named[label or f'section_{i:02d}'] = section
    assert ph[0][1:3] == (192, 0)
    code = raw[192:192 + ph[0][4]]
    cs = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
    cs.skipdata = True
    text_section = next((s for s in sections if s[1] == 1 and s[2] & 4 and (s[3] == 0) and s[5]))
    instructions = list(cs.disasm(code[:text_section[5]], 0))
    (REPORT / 'native-disassembly.txt').write_text('\n'.join((f'{i.address:08x} {i.bytes.hex()} {i.mnemonic:8} {i.op_str}' for i in instructions)), encoding='utf-8')
    candidates = []
    for section_name, section in named.items():
        if not section[5] or section[1] != 1 or (not section[2] & 2):
            continue
        blob = raw[section[4]:section[4] + section[5]]
        for match in re.finditer(b'[\\x20-\\x7e\\x80-\\xff]{3,}', blob):
            for encoding in ('cp932', 'utf-8'):
                try:
                    text = match.group().decode(encoding)
                except UnicodeDecodeError:
                    continue
                if re.search('[\\u3040-\\u30ff]', text) or (encoding == 'cp932' and any((k in text.lower() for k in ('font', 'cmn.pak', 'pct_mess', 'data/', 'save', 'install')))):
                    candidates.append({'section': section_name, 'address': section[3] + match.start(), 'file_offset': section[4] + match.start(), 'encoding': encoding, 'text': text})
    save('native-display-candidates.json', candidates)
    relocs = []
    for header in ph:
        if header[0] == 1879048352:
            relocs = [struct.unpack_from('<II', raw, header[1] + i) for i in range(0, header[4], 8)]
            break
    index_pairs = [(94096, 94104), (133180, 133200)]
    for high, low in index_pairs:
        assert (high, 65541) in relocs and (low, 65542) in relocs, (hex(high), hex(low))
        assert struct.unpack_from('<I', code, high)[0] & 65535 == 12
        assert struct.unpack_from('<I', code, low)[0] & 65535 == 38768
    table_references = []
    for i, instruction in enumerate(instructions):
        word = int.from_bytes(instruction.bytes, 'little')
        if word >> 26 not in (9, 13):
            continue
        source_reg = word >> 21 & 31
        for earlier in reversed(instructions[max(0, i - 12):i]):
            value = int.from_bytes(earlier.bytes, 'little')
            if value >> 26 == 15 and value >> 16 & 31 == source_reg:
                low = word & 65535
                if word >> 26 == 9 and low >= 32768:
                    low -= 65536
                address = ((value & 65535) << 16) + low
                if 580384 <= address <= 581555:
                    table_references.append({'high_pc': earlier.address, 'low_pc': instruction.address, 'target': address})
                break
    config = {'original_elf_sha256': hashlib.sha256(raw).hexdigest(), 'program_headers': ph, 'sections': named, 'segment0_file_offset': ph[0][1], 'segment0_size': ph[0][4], 'segment1_base': ph[1][2], 'old_segment1_memsz': ph[1][5], 'relocation_header': next((h for h in ph if h[0] == 1879048352)), 'index_pairs': index_pairs, 'original_index_buffer': 759664, 'glyph_count_global': 764424, 'font_manager_global': 759604, 'common_loader': 337824, 'font_init': 94028, 'font_lookup': 257128, 'page_calculation': 257748, 'font_draw': 262068, 'native_metrics': 418900, 'name_helper': 4828, 'font_data_table_xref_leads': table_references, 'runtime_tested': False}
    save('native-config.json', config)
    spans = ((4828, 480), (103808, 384), (133104, 160), (255488, 864))
    display = []
    for start, length in spans:
        display += [f'{i.address:08x} {i.mnemonic:8} {i.op_str}' for i in instructions if start <= i.address < start + length]
    (REPORT / 'native-focused-disassembly.txt').write_text('\n'.join(display), encoding='utf-8')
    print('ELF', ph, 'sections', {k: (hex(v[3]), v[5]) for k, v in named.items()})
    print('XREFS', table_references)
    print('STRINGS', json.dumps([x for x in candidates if x['address'] >= text_section[5]], ensure_ascii=False, indent=1)[:24000])
    print('FOCUSED', '\n'.join(display[:210]))
    progress(_ptp_config.value('text_data_d5147cdeed'))
if __name__ == '__main__':
    main()
