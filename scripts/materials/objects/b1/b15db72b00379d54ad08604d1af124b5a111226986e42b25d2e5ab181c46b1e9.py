# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
def _historical_source_entry():
    """誰にでも裏がある -True or Lie？-: use the checked RealLive reader.

Source defaults and window configuration are validated by happygift_extract;
control flow starts at GAMEEXE.INI SEEN_START=0010 in this release.
"""
    import os
    from pathlib import Path as _ScriptPath
    _SCRIPT_DIR = _ScriptPath(__file__).resolve().parent
    from pathlib import Path
    import argparse, subprocess, sys, shutil
    ROOT = Path(os.environ.get('VNTRANS_HOME', os.getcwd()))
    TITLE = '[PC-JP]誰にでも裏がある -True or Lie？-'
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source', type=Path, default=Path(__import__('os').environ.get('PRETRANS_PATH_8E203A2BFAAA', 'input/DAREURA')))
    ap.add_argument('--publish', action='store_true')
    args = ap.parse_args()
    for script, extra in [('happygift_inspect.py', ['--source', str(args.source), '--work', str(ROOT / __import__('os').environ.get('PRETRANS_PATH_A015F69B3460', 'work'))]), ('_lib/dareura_scope.py', [])]:
        subprocess.run([sys.executable, '-B', '-X', 'utf8', str(_SCRIPT_DIR / script), *extra], check=True)
    command = [sys.executable, '-B', '-X', 'utf8', str(_SCRIPT_DIR / 'happygift_extract.py'), '--source', str(args.source), '--work', str(ROOT / __import__('os').environ.get('PRETRANS_PATH_A015F69B3460', 'work')), '--title', TITLE, '--start', '10']
    if args.publish:
        command.append('--publish')
    subprocess.run(command, check=True)
    if args.publish:
        destination = ROOT / __import__('os').environ.get('PRETRANS_PATH_D7C941625671', 'input/allow') / f'{TITLE}.sources.json'
        destination.parent.mkdir(exist_ok=True)
        shutil.copyfile(ROOT / __import__('os').environ.get('PRETRANS_PATH_54B487E2F818', 'input/line_origins.json'), destination)
if __name__ == '__main__':
    import argparse
    _description = 'Historical source reference. Adapt explicit paths, dependencies and output handling before use; original entry is not invoked.'
    argparse.ArgumentParser(description=_description).parse_args()
    raise SystemExit(_description)
