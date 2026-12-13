import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import json
import re
import struct
import sys
from datetime import datetime
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_042e4aad6b'))

def progress(text):
    time = datetime.now().astimezone().isoformat(timespec='seconds')
    for path in (REPORT / '进度.md', Path(_ptp_config.value('input_ad8c236838'))):
        with path.open('a', encoding='utf-8') as f:
            f.write(f'\n- {time} [Solomon 地 PSP] {text}\n')

def load():
    data = (WORK / 'original/EBOOT.elf').read_bytes()
    phoff, shoff = struct.unpack_from('<II', data, 28)
    phsize, phnum, shsize, shnum, shstr = struct.unpack_from('<5H', data, 42)
    ph = [struct.unpack_from('<8I', data, phoff + i * phsize) for i in range(phnum)]
    sections = [struct.unpack_from('<10I', data, shoff + i * shsize) for i in range(shnum)]
    sym = data[sections[shstr][4]:sections[shstr][4] + sections[shstr][5]]
    names = [sym[s[0]:].split(b'\x00')[0].decode() for s in sections]
    return (data, ph, dict(zip(names, sections)))

def main():
    data, ph, sections = load()
    print('PH', ph)
    print('SECTIONS', {k: (hex(v[3]), hex(v[4]), hex(v[5])) for k, v in sections.items()})
    code = sections.get('.text', (0, 0, 0, ph[0][2], ph[0][1], ph[0][4]))
    cs = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
    cs.skipdata = True
    ins = list(cs.disasm(data[code[4]:code[4] + code[5]], code[3]))
    (REPORT / 'native-disassembly.txt').write_text('\n'.join((f'{x.address:08x} {x.bytes.hex()} {x.mnemonic:8} {x.op_str}' for x in ins)), encoding='utf-8')
    strings = []
    for secname, sec in {'segment0': code}.items():
        region = data[sec[4]:sec[4] + sec[5]]
        for m in re.finditer(b'[^\\x00]{3,}\\x00', region[495616:]):
            text = m.group()[:-1]
            try:
                value = text.decode('cp932')
            except UnicodeDecodeError:
                continue
            if any((s in value.lower() for s in ('cmn', 'font', 'pct_', 'name', 'message'))) or any(('\u3040' <= c <= '鿿' for c in value)):
                strings.append({'address': sec[3] + 495616 + m.start(), 'offset': sec[4] + 495616 + m.start(), 'text': value})
    (REPORT / 'native-string-addresses.json').write_text(json.dumps(strings, ensure_ascii=False, indent=2), encoding='utf-8')
    visible = [s for s in strings if all((ord(c) >= 32 or c in '\n\r\t' for c in s['text'])) and 524288 <= s['address'] < 589824]
    print('STRINGS', visible)
    if len(sys.argv) > 1:
        start = int(sys.argv[1], 0)
        size = int(sys.argv[2], 0) if len(sys.argv) > 2 else 384
        print('\n'.join((f'{x.address:08x} {x.mnemonic:8} {x.op_str}' for x in ins if start <= x.address < start + size)))
if __name__ == '__main__':
    main()
