raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import subprocess, shutil, concurrent.futures, re, json
ROOT = Path(__file__).parent
DATA = ROOT / 'src/[PC-JP]王宮夜想曲/program files/月下氷人/王宮夜想曲/data'
EXE = ROOT / 'bin/projectorrays-0.2.0.exe'
OUT = ROOT / 'decompiled'
LINGO = ROOT / 'lingo'
LINGO.mkdir(exist_ok=True)

def run(path):
    target = OUT / (path.stem + '.dir')
    if target.exists():
        return {'file': path.name, 'rc': 0, 'reused': True}
    safe = ROOT / 'input' / path.name
    if not safe.exists():
        shutil.copyfile(path, safe)
    result = subprocess.run([str(EXE), 'decompile', str(safe), '-o', str(OUT), '--dump-scripts'], capture_output=True, encoding='utf-8', errors='replace')
    (ROOT / (path.name + '.decompile.log')).write_text(result.stdout + result.stderr, encoding='utf-8')
    return {'file': path.name, 'rc': result.returncode, 'success': target.exists()}
paths = [p for p in sorted(DATA.iterdir()) if p.suffix in ('.dxr', '.cxt')]
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
    rows = list(executor.map(run, paths))
for row in rows:
    print(row)
for path in sorted(OUT.rglob('*.ls')):
    relative = path.relative_to(OUT)
    gamefile = relative.parts[0]
    match = re.match('(\\w+) (\\d+)', path.name)
    if not match:
        raise ValueError(path.name)
    text = path.read_bytes().decode('cp932', 'strict')
    dest = LINGO / gamefile / (match[1] + '_' + match[2] + '.ls')
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(text, encoding='utf-8', newline='\n')
(ROOT / 'decompile_results.json').write_text(json.dumps(rows, indent=2), encoding='utf-8')
print('Decoded Lingo scripts:', len(list(LINGO.rglob('*.ls'))))
