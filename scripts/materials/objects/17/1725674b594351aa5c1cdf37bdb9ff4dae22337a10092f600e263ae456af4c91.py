raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_80e860080d as _ptp_config
import sys
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
ROOT = Path(_ptp_config.value('input_4dc72ac540'))
sys.path[:0] = [str(ROOT / 'softwrap_v103/pydeps'), str(ROOT), _ptp_config.value('input_e4519da730'), _ptp_config.value('input_4d77bb2b03'), _ptp_config.value('input_aab73c56f3')]
import build_revision as b
import json, zipfile, struct, hashlib, re
from collections import Counter
from cpk import CPK
from bws_stcm_rewrite import layout
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
import lz4.block
W = ROOT / 'softwrap_v103'
W.mkdir(exist_ok=True)
BASE = Path(_ptp_config.value('input_e67b0b9dee'))
assert b.sha(BASE.read_bytes()) == '198631abf0c12021f54891e5637a3b63039217f1c96c50f83654385a318781bd'
with zipfile.ZipFile(BASE) as z:
    assert z.testzip() is None
    for leaf in ('DATA.cpk', 'SYSTEM.cpk'):
        dst = W / 'baseline' / leaf
        dst.parent.mkdir(exist_ok=True)
        if not dst.exists():
            dst.write_bytes(z.read(b.PREFIX + leaf))
data = CPK(str(W / 'baseline/DATA.cpk'))
source = CPK(str(ROOT / 'build/source_romfs/romfs/CONTENTS/DATA.cpk'))
try:
    entries = b.read_entry_map(data)
    srcs = b.read_entry_map(source)
    rows = []
    special = []
    for member, e in entries.items():
        if not member.upper().startswith(('SCRIPT/', 'SCRIPT_FD/')) or not member.endswith('.DAT'):
            continue
        raw = data.raw(e)
        dst = W / 'baseline/members' / member
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(raw)
        if not raw.startswith(b'STCM2L'):
            continue
        if Path(member).name in b.REWRITE_EXCLUDED_SCRIPT_BASENAMES:
            continue
        if Path(member).name == '1100.DAT' and member != b.VISIBLE_FD_UNLOCK_SCRIPT:
            continue
        for off, role, ident, text, boundary in b.scan(dst):
            if role == 'TEXT':
                rows.append(dict(member=member, off=off, id=ident, text=text, boundary=boundary))
                if any((s in text.replace('#n', '') for s in ('震撼夜暗', '灰色之中时', '谣言伴随着'))):
                    special.append(rows[-1])
    (W / 'dialogue_inventory.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
    print('DIALOGUE', len(rows), 'line_counts', dict(Counter((r['text'].count('#n') + 1 for r in rows))))
    print('SPECIAL', json.dumps(special, ensure_ascii=False))
    print('MACROS', Counter((t for r in rows for t in b.MACRO.findall(r['text']))))
    option = []
    for leaf in ('strOption.gstr', 'strSystem.gstr'):
        member = 'DATABASE/' + leaf
        old = b.read_gstl(source.raw(srcs[member]))['rows']
        new = b.read_gstl(data.raw(entries[member]))['rows']
        for x, y in zip(old, new):
            if leaf == 'strOption.gstr':
                option.append(dict(key=x['key'], source=x['value'], translation=y['value']))
    (W / 'settings_inventory.json').write_text(json.dumps(option, ensure_ascii=False, indent=2), encoding='utf-8')
    print('SETTINGS', json.dumps(option, ensure_ascii=False))
finally:
    data.f.close()
    source.f.close()
nso = (ROOT / 'build/source_exefs/exefs/main').read_bytes()
flags = struct.unpack_from('<I', nso, 12)[0]
flat = bytearray()
for i, off in enumerate((16, 32, 48)):
    fileoff, memoff, size = struct.unpack_from('<III', nso, off)
    packed = struct.unpack_from('<I', nso, 96 + i * 4)[0]
    raw = nso[fileoff:fileoff + (packed if flags & 1 << i else size)]
    if flags & 1 << i:
        raw = lz4.block.decompress(raw, uncompressed_size=size)
    assert len(raw) == size
    if len(flat) < memoff + size:
        flat.extend(b'\x00' * (memoff + size - len(flat)))
    flat[memoff:memoff + size] = raw
(W / 'main.flat').write_bytes(flat)
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
out = []
for start, end in ((596176, 597232), (468272, 469120), (904640, 905216), (975968, 976272), (898880, 899152)):
    out.append(f'RANGE {start:x} {end:x}')
    out.extend((f'{i.address:08x} {i.mnemonic} {i.op_str}' for i in md.disasm(bytes(flat[start:end]), start)))
(W / 'native_geometry.txt').write_text('\n'.join(out), encoding='utf-8')
print('NATIVE SAVED', len(flat))
