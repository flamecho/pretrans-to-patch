"""Bind native message evidence to the supplied Gakuen 1.1 executable."""
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import hashlib
import json
import re
import struct
import sys
from dx4_read import DX4
ROOT = Path(_ptp_config.value('input_23fab2470b'))
WORK = ROOT / _ptp_config.value('input_7815d4c4e0')
OLD = ROOT / '解析报告/证据/[JP]神様(仮) 路地裏繚乱編'
sys.path.insert(0, str(ROOT / 'resources/python_packages/kamisama_static_20261211'))
import capstone

def sha(data):
    return hashlib.sha256(data).hexdigest()

def main():
    current = WORK / 'install_update11/app/Taskforce2.exe'
    previous = OLD / 'retained_work_evidence/install_update11/app/Taskforce2.exe'
    data, old = (current.read_bytes(), previous.read_bytes())
    pe = struct.unpack_from('<I', data, 60)[0]
    assert data[pe:pe + 4] == b'PE\x00\x00'
    imagebase = struct.unpack_from('<I', data, pe + 24 + 28)[0]
    assert imagebase == 4194304
    sections = []
    opt = struct.unpack_from('<H', data, pe + 20)[0]
    count = struct.unpack_from('<H', data, pe + 6)[0]
    for off in range(pe + 24 + opt, pe + 24 + opt + count * 40, 40):
        name = data[off:off + 8].rstrip(b'\x00').decode('ascii')
        size, rva, rawsize, rawoff = struct.unpack_from('<4I', data, off + 8)
        sections.append(dict(name=name, rva=rva, size=size, rawsize=rawsize, rawoff=rawoff))

    def native_bytes(start, end):
        rva = start - imagebase
        sec = next((s for s in sections if s['rva'] <= rva < s['rva'] + s['rawsize']))
        off = sec['rawoff'] + rva - sec['rva']
        return (off, data[off:off + end - start])
    ranges = [(4538560, 4539552, 'tokenizer and message block boundary'), (4545429, 4547408, 'name, voice, fullwidth-at removal, submit and wait'), (4560144, 4562080, 'scenario and name configuration readers')]
    evidence = dict(exe_sha256=sha(data), previous_exe_sha256=sha(old), imagebase=hex(imagebase), sections=sections, runtime_tested=False, ranges=[])
    dis = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    text = []
    for start, end, purpose in ranges:
        off, block = native_bytes(start, end)
        assert block == old[off:off + len(block)], purpose
        evidence['ranges'].append(dict(start=hex(start), end=hex(end), file_offset=off, sha256=sha(block), identical_to_verified_previous=True, purpose=purpose))
        text.append(f'\n; {purpose}\n')
        text.extend((f'{i.address:08x} {i.bytes.hex():24} {i.mnemonic:10} {i.op_str}\n' for i in dis.disasm(block, start)))
    off, end = (2918368, 2919388)
    assert data[off:end] == old[off:end]
    registry = sorted({s[:-1].decode('ascii').casefold() for s in re.findall(b'[A-Z_]{2,}\\0', data[off:end])} | {'return', 'macro', 'endmacro', 'endm', 'se', 'bgm'})
    evidence['command_registry'] = dict(file_offset=off, end=end, sha256=sha(data[off:end]), identical_to_verified_previous=True, commands=registry)
    (WORK / 'native_evidence.json').write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    (WORK / 'native_disassembly.txt').write_text(''.join(text), encoding='utf8')
    (WORK / 'command_registry.json').write_text(json.dumps(registry, indent=2) + '\n', encoding='utf8')
    with DX4(WORK / 'install_base/app/kamisama1/System.bin') as archive:
        for name in ['NamePlate/Red/azumi.png', 'NamePlate/Red/seito_a.png']:
            (WORK / Path(name).name).write_bytes(archive.read(name))
    print(json.dumps(evidence, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
