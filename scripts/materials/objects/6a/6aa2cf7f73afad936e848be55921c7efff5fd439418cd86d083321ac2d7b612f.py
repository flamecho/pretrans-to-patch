"""Regenerate tables.py from mapping.py (single source of truth)."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import importlib.util, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('mapping', os.path.join(HERE, 'mapping.py'))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
out = ['# -*- coding: utf-8 -*-', '# Auto-generated shared tables for Bad Apple Wars.  Source: mapping.py', f'NAME = {m.NAME!r}', f'LOWSHIFT = {m.LOWSHIFT!r}', 'LOWIDX = {']
for k in sorted(m.LOWIDX):
    v = m.LOWIDX[k]
    out.append(f'    0x{k:04x}: {v!r},')
out.append('}')
out.append('')
out.append('EXC = {')
for k in sorted(m.EXC):
    out.append(f'    0x{k:04x}: {m.EXC[k]!r},')
out.append('}')
out.append('')
with open(os.path.join(HERE, 'tables.py'), 'w', encoding='utf-8') as fp:
    fp.write('\n'.join(out))
print('tables.py regenerated: LOWIDX', len(m.LOWIDX), 'EXC', len(m.EXC))
