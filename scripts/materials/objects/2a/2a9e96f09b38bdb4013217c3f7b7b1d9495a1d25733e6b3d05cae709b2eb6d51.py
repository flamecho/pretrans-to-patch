"""Fire-only read-only format discovery; sibling addresses are never assumed."""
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
    elf = (WORK / 'original/EBOOT.elf').read_bytes()
    phoff, shoff = struct.unpack_from('<II', elf, 28)
    phsize, phnum, shsize, shnum, shstr = struct.unpack_from('<5H', elf, 42)
    ph = [struct.unpack_from('<8I', elf, phoff + i * phsize) for i in range(phnum)]
    sections = [struct.unpack_from('<10I', elf, shoff + i * shsize) for i in range(shnum)]
    save('elf-structure.json', {'sha256': hashlib.sha256(elf).hexdigest(), 'program_headers': ph, 'sections': sections})
    codeph = next((p for p in ph if p[0] == 1 and p[2] == 0))
    code = elf[codeph[1]:codeph[1] + codeph[4]]
    textsec = next((s for s in sections if s[1] == 1 and s[2] & 4 and s[5] and (s[3] == 0)))
    cs = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
    cs.skipdata = True
    insns = list(cs.disasm(code[:textsec[5]], 0))
    (REPORT / 'native-disassembly.txt').write_text('\n'.join((f'{x.address:08x} {x.bytes.hex()} {x.mnemonic:9} {x.op_str}' for x in insns)), encoding='utf-8')
    strings = []
    for index, s in enumerate(sections):
        if s[1] != 1 or not s[2] & 2 or (not s[5]) or s[2] & 4:
            continue
        blob = elf[s[4]:s[4] + s[5]]
        for m in re.finditer(b'[\\x20-\\x7e\\x80-\\xff]{3,}', blob):
            for encoding in ('cp932', 'utf-8'):
                try:
                    value = m.group().decode(encoding)
                except UnicodeDecodeError:
                    continue
                if re.search('[\\u3040-\\u30ff]', value) or any((k in value.lower() for k in ('font', 'pct', '.tx', 'data.dat', '.tbl', 'save', 'install'))):
                    strings.append({'section': index, 'address': s[3] + m.start(), 'file_offset': s[4] + m.start(), 'encoding': encoding, 'text': value})
    save('native-display-candidates.json', strings)
    print('PH', ph, 'TEXT', textsec)
    print('STRINGS', json.dumps(strings, ensure_ascii=False))
    resource = next((WORK / 'members').glob('00001_*')).read_bytes()
    txs = []
    for m in re.finditer(re.escape(b'xt.\x0000.1'), resource):
        off = m.start()
        txs.append({'offset': off, 'hex': hex(off), 'head': resource[off:off + 48].hex(), 'words': list(struct.unpack_from('<12I', resource, off))})
    print('TX', json.dumps(txs))
    print('BEGIN_AFTER_TABLE', resource[131072:131072 + 256].hex())
    print('TAIL', resource[-512:].hex())
    save('raw-resource-survey.json', {'bytes': len(resource), 'sha256': hashlib.sha256(resource).hexdigest(), 'textures': txs})
    inv = json.loads((REPORT / 'resource-inventory.json').read_text(encoding='utf-8'))
    print('SMALL_NONMEDIA', [(e['index'], e['size'], e['magic'][:32]) for e in inv['entries'] if 0 < e['size'] < 8192 and (not e['magic'].startswith(('78742e00', '52494646', '504d46', '415452')))][:60])
    progress(_ptp_config.value('text_data_7b983e6c84'))
if __name__ == '__main__':
    main()
