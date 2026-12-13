raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_99339a0b05 as _ptp_config
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import time
import urllib.request
ROOT = Path(__file__).parent
DEST = Path(_ptp_config.value('input_6a565ef7c5'))
JOBS = []
for lang, folder in (('SC', 'SimplifiedChinese'), ('JP', 'Japanese')):
    for weight in ('Regular', 'SemiBold', 'Bold') if lang == 'SC' else ('Regular', 'Bold'):
        filename = f'SourceHanSerif{lang}-{weight}.otf'
        JOBS.append((f'source-han-serif/{filename}', f'https://raw.githubusercontent.com/adobe-fonts/source-han-serif/release/OTF/{folder}/{filename}'))
JOBS += [('source-han-serif/LICENSE.txt', 'https://raw.githubusercontent.com/adobe-fonts/source-han-serif/release/LICENSE.txt'), ('source-han-serif/README.md', 'https://raw.githubusercontent.com/adobe-fonts/source-han-serif/release/README.md'), ('genyo-font/README.md', 'https://raw.githubusercontent.com/ButTaiwan/genyo-font/master/README.md'), ('genryu-font/README.md', 'https://raw.githubusercontent.com/ButTaiwan/genryu-font/master/README.md')]

def fetch(job):
    relative, url = job
    target = DEST / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_file() and target.stat().st_size > 0:
        data = target.read_bytes()
        return dict(file=str(target), url=url, bytes=len(data), sha256=hashlib.sha256(data).hexdigest(), cached=True)
    error = None
    for attempt in range(2):
        try:
            request = urllib.request.Request(url, headers={'User-Agent': 'PeriodCube-local-font-comparison'})
            with urllib.request.urlopen(request, timeout=45) as response:
                data = response.read()
            assert data and (not data.startswith(b'<html'))
            target.write_bytes(data)
            return dict(file=str(target), url=url, bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        except Exception as exc:
            error = f'{type(exc).__name__}: {exc}'
    return dict(file=str(target), url=url, error=error)
results = []
with ThreadPoolExecutor(max_workers=5) as pool:
    pending = [pool.submit(fetch, job) for job in JOBS]
    for future in as_completed(pending):
        result = future.result()
        results.append(result)
        print(json.dumps(result, ensure_ascii=False), flush=True)
        (ROOT / 'font_downloads.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
