raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b76081052e as _ptp_config
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import json
import urllib.request
DEST = Path(_ptp_config.value('input_333fbb5f20'))
ROOT = 'https://raw.githubusercontent.com/adobe-fonts/source-han-sans/release/'

def fetch(relative):
    url = ROOT + relative
    target = DEST / Path(relative).name
    if target.exists():
        data = target.read_bytes()
    else:
        with urllib.request.urlopen(url, timeout=45) as response:
            data = response.read()
        target.write_bytes(data)
    if target.suffix == '.otf':
        assert data[:4] == b'OTTO' and len(data) > 1000000
    return {'path': str(target), 'url': url, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}

def main():
    DEST.mkdir(exist_ok=True)
    items = [f'OTF/SimplifiedChinese/SourceHanSansSC-{weight}.otf' for weight in ('Normal', 'Regular', 'Medium')]
    items += ['LICENSE.txt']
    with ThreadPoolExecutor(max_workers=4) as pool:
        records = list(pool.map(fetch, items))
    (DEST / 'provenance.json').write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(records, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
