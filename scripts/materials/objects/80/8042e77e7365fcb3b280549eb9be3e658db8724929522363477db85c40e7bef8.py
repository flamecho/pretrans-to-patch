raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import subprocess, concurrent.futures, json, re
ROOT = Path(__file__).parent
OUT = ROOT / 'decompiled'
EXE = ROOT / 'bin/projectorrays-0.2.0.exe'

def run(path):
    chunks = OUT / path.stem / 'chunks'
    if list(chunks.glob('CASt-*.json')):
        return (path.name, 'reused')
    result = subprocess.run([str(EXE), 'decompile', str(path), '-o', str(OUT), '--dump-json'], capture_output=True, encoding='utf-8', errors='replace')
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    return (path.name, 'dumped')
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
    for row in executor.map(run, sorted((ROOT / 'input').iterdir())):
        print(*row)
for stem in ('prologue', 'top', 'kyotu'):
    members = []
    for path in (OUT / stem / 'chunks').glob('CASt-*.json'):
        raw = path.read_bytes()
        if not re.search(b'"type": (?:3|12),', raw):
            continue
        try:
            item = json.loads(re.sub('(?<!\\\\)\\\\x([0-9a-fA-F]{2})', _ptp_config.value('input_dc7c679c7d'), raw.decode('latin1')))
        except json.JSONDecodeError as e:
            print('BAD JSON', path.name, repr(raw[max(0, e.pos - 50):e.pos + 90]))
            raise
        if item['type'] in (3, 12):
            name = item.get('info', {}).get('name', '').encode('latin1').decode('cp932')
            members.append((path.name, item['type'], name))
    print(stem, 'text members', len(members), members[:35])
for path in sorted((ROOT / 'raw').glob('top.dxr.texts.json')):
    print('top STXT:', [(x['index'], x['text'][:150]) for x in json.loads(path.read_text(encoding='utf-8'))])
