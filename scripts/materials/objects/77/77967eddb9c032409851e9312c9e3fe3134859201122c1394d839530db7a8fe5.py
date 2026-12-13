raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import sys, collections
sys.path.insert(0, str(Path(_ptp_config.value('input_d400c50762')) / 'pythonpkgs'))
import dnfile
p = dnfile.dnPE(str(Path(_ptp_config.value('input_d400c50762')) / 'unity_core' / 'Assembly-CSharp.dll'))
print('CLR', (p.net.struct.MajorRuntimeVersion, p.net.struct.MinorRuntimeVersion), 'types', len(p.net.mdtables.TypeDef), 'methods', len(p.net.mdtables.MethodDef))
need = ('script', 'message', 'text', 'story', 'scenario', 'select', 'choice', 'label', 'call', 'event', 'read', 'command', 'asset')
for row in p.net.mdtables.TypeDef:
    ns = str(row.TypeNamespace)
    name = str(row.TypeName)
    full = (ns + '.' if ns else '') + name
    meth = []
    for mr in row.MethodList:
        m = mr.row
        n = str(m.Name)
        if any((x in n.lower() for x in need)):
            meth.append(n)
    if any((x in full.lower() for x in need)) or meth:
        print(full, 'METHODS=', ','.join(meth[:80]))
