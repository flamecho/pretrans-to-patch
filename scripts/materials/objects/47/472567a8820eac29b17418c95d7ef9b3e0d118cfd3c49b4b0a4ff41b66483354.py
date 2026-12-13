raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import sys
sys.path.insert(0, str(Path(_ptp_config.value('input_3cb1a728fb')) / 'pythonpkgs'))
import dnfile
p = dnfile.dnPE(str(Path(_ptp_config.value('input_3cb1a728fb')) / 'windows_core' / 'Assembly-CSharp.dll'))
for token in [100665280, 100665328, 100665330, 100665331, 100665332, 100665333, 100665708, 100665216, 100665152]:
    rid = token & 16777215
    rows = p.net.mdtables.MethodDef.rows
    row = rows[rid - 1] if 1 <= rid <= len(rows) else None
    print(hex(token), getattr(row, 'Name', '--'), 'RVA ' + hex(row.Rva) if row else '--')
print('types bounds', len(p.net.mdtables.TypeDef), len(p.net.mdtables.MethodDef), len(p.net.mdtables.MethodSpec))
