"""Run the required release/readback gates in order, retaining separate logs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import subprocess
import sys
work = Path(__file__).resolve().parent
for name, args in (('package_release', []), ('verify_release', []), ('verify_generic_zip', []), ('verify_native_full', ['--readback']), ('check_wide_names', []), ('finalize_report', [])):
    print('Running', name, flush=True)
    with (work / (name + '.log')).open('w', encoding='utf-8') as log:
        subprocess.run([sys.executable, '-B', '-X', 'utf8', str(work / (name + '.py')), *args], cwd=str(work), stdout=log, stderr=subprocess.STDOUT, check=True)
    print('Passed', name, flush=True)
