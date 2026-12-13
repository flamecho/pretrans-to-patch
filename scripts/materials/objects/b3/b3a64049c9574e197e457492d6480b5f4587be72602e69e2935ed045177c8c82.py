raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import argparse
import struct
from prepare_shini import archive
p = argparse.ArgumentParser()
p.add_argument('game', choices=('distorted', 'sorayume'))
a = p.parse_args()
w = Path(__file__).resolve().parents[1] / (_ptp_config.value('input_0f13669f4d') + a.game)
if a.game == 'distorted':
    from _lib.gss_scr3 import disasm
else:
    from audit_sorayume import sora
    disasm = sora.D.disasm
entries, data = archive.load(w / 'resources/SCRDATA.BIN', w / 'resources/SCRDATA.ARC')
for e in entries:
    if e['name'] not in ('INIT', 'AUTOEXEC', 'PRG_TEXT', 'PRG_ROUTE', 'PRG_NAME', 'SELECT', 'SELECT2'):
        continue
    raw = archive.unpack_entry(data, e)
    rows, error = disasm(raw)
    assert error is None
    print('SCRIPT', e['name'], 'instructions', len(rows))
    for off, op, n, ident, ops in rows:
        vals = []
        for kind, value in ops:
            if kind == 3:
                vals.append(['str', value])
            else:
                b = bytes.fromhex(value)
                vals.append([kind, int.from_bytes(b, 'little', signed=True), value])
        print(hex(off), hex(op), ident, vals)
