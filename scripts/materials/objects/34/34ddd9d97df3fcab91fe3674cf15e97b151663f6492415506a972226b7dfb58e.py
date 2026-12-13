"""Freeze the final layout only after independent semantic invariants pass."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import subprocess
import sys
work = Path(__file__).resolve().parent
for name in ('layout_text', 'audit_semantics', 'review_breaks', 'build_resources'):
    print('Running', name, flush=True)
    with (work / (name + '.log')).open('w', encoding='utf-8') as log:
        subprocess.run([sys.executable, '-B', '-X', 'utf8', str(work / (name + '.py'))], cwd=str(work), stdout=log, stderr=subprocess.STDOUT, check=True)
    print('Passed', name, flush=True)
