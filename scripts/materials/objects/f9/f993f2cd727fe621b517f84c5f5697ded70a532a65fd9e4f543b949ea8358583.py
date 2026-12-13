raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import sys
sys.path.insert(0, str(Path(_ptp_config.value('input_a8975062e5')) / 'pythonpkgs'))
import dnfile
p = dnfile.dnPE(str(Path(_ptp_config.value('input_a8975062e5')) / 'windows_core' / 'Assembly-CSharp.dll'))
for t in p.net.mdtables.TypeDef:
    name = (str(t.TypeNamespace) + '.' if str(t.TypeNamespace) else '') + str(t.TypeName)
    if name in ('WAS.TextController', 'WAS.WASmessage', 'SelectLabelController', 'WAS.ScriptLauncherController', 'WAS.WASexternal', 'WAS.WASif', 'WAS.WASparams'):
        print('\nTYPE', name)
        for r in t.MethodList:
            print(r.row.Name, hex(r.row.Rva), r.row.Signature.value.hex())
