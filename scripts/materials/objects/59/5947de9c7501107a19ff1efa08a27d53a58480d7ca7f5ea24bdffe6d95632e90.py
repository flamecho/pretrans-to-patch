raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_50b437fb59 as _ptp_config
from collections import defaultdict
from pathlib import Path
import re
import struct
import sys
import zipfile
from inspect_choices import WORK, BASE
SKILL = Path(_ptp_config.value('input_7f6a49cc52'))
SNAPSHOT = SKILL / 'project-cases/sins-of-kaleido-ns-20261205/revision-v0.3.10/sources'
sys.path[:0] = [str(SNAPSHOT), str(SNAPSHOT / 'dependencies')]
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
import probe_and_fix_literal_initialization_20261205 as image_tools
import inspect_voice_methods_20261205 as method_tools
image_tools.SOURCE = WORK / 'original/main'

def load_native():
    raw, orig = image_tools.original_image()
    with zipfile.ZipFile(BASE) as archive:
        ips = archive.read(image_tools.IPS_MEMBER)
    patched = image_tools.apply_patch(orig, image_tools.parse_patch(ips))
    return (raw, orig, patched)

def dump_methods():
    import json
    import tempfile
    db = WORK / 'all_method_addresses.json'
    if not db.exists():
        root = WORK / 'method_view'
        place = root / 'source_unpack/source_assets/Data/Managed/Metadata'
        place.mkdir(parents=True, exist_ok=True)
        (place / 'global-metadata.dat').write_bytes((WORK / 'original/global-metadata.dat').read_bytes())
        method_tools.ROOT = root
        method_tools.WORK = WORK
        method_tools.main()
    return json.loads(db.read_text(encoding='utf-8'))

def main():
    methods = dump_methods()
    _, orig, mod = load_native()
    primary = 'Select(Set|Sight|Wait|Exec|End|Start|Show|Get|Decide)|Choice|CSelect'
    selected = [m for m in methods if m['address'] and re.search(primary, m['class'] + '.' + m['name'], re.I) and (m['assembly'] in ('Assembly-CSharp.dll', 'Assembly-CSharp-firstpass.dll', 'Naninovel.Runtime.dll'))]
    by_pc = defaultdict(list)
    for method in methods:
        if method['address']:
            by_pc[method['address']].append(method['class'] + '.' + method['name'])
    next_by_pc = dict(zip(sorted(by_pc), sorted(by_pc)[1:]))
    dis = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    with (WORK / 'choice_disassembly.txt').open('w', encoding='utf-8') as output:
        for m in selected:
            pc = m['address']
            end = next_by_pc.get(pc, pc + 4096)
            line = f"{pc:08x} {m['assembly']} {m['class']}.{m['name']} ({m['parameter_count']}) {min(end - pc, 10240):#x}"
            print(line)
            print('\n' + line, file=output)
            for at, size, op, operands in dis.disasm_lite(mod[pc:min(end, pc + 10240)], pc):
                more = ''
                if op in ('b', 'bl') and operands.startswith('#0x'):
                    items = by_pc.get(int(operands[1:], 16), [])
                    more = ','.join(items[:4])
                changed = '*' if mod[at:at + size] != orig[at:at + size] else ' '
                print(f'{at:08x}{changed} {op:8s} {operands:30s} {more}', file=output)
if __name__ == '__main__':
    main()
