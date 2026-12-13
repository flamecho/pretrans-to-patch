raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_99339a0b05 as _ptp_config
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import urllib.request
import json
import sys
ROOT = Path(__file__).parent
FONTDIR = Path(_ptp_config.value('input_30d32f662e'))
inventory = json.loads((ROOT / 'font_repository_lists.json').read_text(encoding='utf-8'))['source']
targets = [e for e in inventory if e['name'] in ('SourceHanSerifSC-Bold.otf', 'SourceHanSerifSC-Regular.otf')]
if len(sys.argv) > 1 and sys.argv[1] == 'genryu':
    FONTDIR = Path(_ptp_config.value('input_878ca9ea3d'))
    targets = [dict(name='GenRyuMin2JP-B.otf', size=16185520, download_url='https://raw.githubusercontent.com/ButTaiwan/genryu-font/master/otf/JP/GenRyuMin2JP-B.otf')]
jobs = []
for entry in targets:
    if (FONTDIR / entry['name']).exists():
        continue
    directory = ROOT / 'downloads' / entry['name']
    directory.mkdir(parents=True, exist_ok=True)
    step = 1024 * 1024
    for start in range(0, entry['size'], step):
        stop = min(start + step, entry['size']) - 1
        jobs.append((entry, start, stop, directory / f'{start:08d}.part'))

def fetch(job):
    entry, start, stop, target = job
    if target.exists() and target.stat().st_size == stop - start + 1:
        return (entry['name'], start, True)
    last_error = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(entry['download_url'], headers={'User-Agent': 'font-preview-local', 'Range': f'bytes={start}-{stop}'})
            with urllib.request.urlopen(req, timeout=25) as response:
                if response.status != 206:
                    raise ValueError(f'Range ignored: status={response.status}')
                data = response.read(stop - start + 2)
            if len(data) != stop - start + 1:
                raise ValueError(f'short block: {len(data)}')
            target.write_bytes(data)
            return (entry['name'], start, True)
        except Exception as exc:
            last_error = str(exc)
    return (entry['name'], start, last_error)
with ThreadPoolExecutor(max_workers=10) as pool:
    for future in as_completed([pool.submit(fetch, j) for j in jobs]):
        print(*future.result(), flush=True)
for entry in targets:
    path = FONTDIR / entry['name']
    if path.exists():
        continue
    directory = ROOT / 'downloads' / entry['name']
    parts = sorted(directory.glob('*.part'))
    if sum((p.stat().st_size for p in parts)) != entry['size']:
        print('incomplete', entry['name'], flush=True)
        continue
    data = b''.join((p.read_bytes() for p in parts))
    gitsha = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\x00' + data).hexdigest()
    if 'sha' in entry:
        assert gitsha == entry['sha'], (entry['name'], gitsha)
    path.write_bytes(data)
    print('complete', entry['name'], 'git_blob_sha1', gitsha, 'sha256', hashlib.sha256(data).hexdigest(), flush=True)
