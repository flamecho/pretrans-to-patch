raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_99339a0b05 as _ptp_config
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import urllib.request
ROOT = Path(__file__).parent
DEST = Path(_ptp_config.value('input_b0200ceae8'))
JOBS = [('genyo_tree.json', 'https://api.github.com/repos/ButTaiwan/genyo-font/git/trees/master?recursive=1', ROOT), ('genryu_tree.json', 'https://api.github.com/repos/ButTaiwan/genryu-font/git/trees/master?recursive=1', ROOT), ('SourceHanSerif-Regular.otf', 'https://raw.githubusercontent.com/adobe-fonts/source-han-serif/release/OTF/Japanese/SourceHanSerif-Regular.otf', DEST / 'source-han-serif'), ('SourceHanSerif-Bold.otf', 'https://raw.githubusercontent.com/adobe-fonts/source-han-serif/release/OTF/Japanese/SourceHanSerif-Bold.otf', DEST / 'source-han-serif')]

def fetch(job):
    name, url, directory = job
    target = directory / name
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'PeriodCube-font-research'}), timeout=40) as response:
            data = response.read()
        target.write_bytes(data)
        result = dict(file=str(target), url=url, bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        if name.endswith('_tree.json'):
            tree = json.loads(data)
            result['fonts'] = [e['path'] for e in tree.get('tree', []) if e['path'].endswith('.otf')][:60]
        return result
    except Exception as exc:
        return dict(file=str(target), url=url, error=f'{type(exc).__name__}: {exc}')
results = []
with ThreadPoolExecutor(max_workers=4) as pool:
    for future in as_completed([pool.submit(fetch, job) for job in JOBS]):
        result = future.result()
        results.append(result)
        print(json.dumps(result, ensure_ascii=False), flush=True)
        (ROOT / 'font_extra_downloads.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
