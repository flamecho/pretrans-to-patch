raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_0ffdd27a63 as _ptp_config
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from project import *
import urllib.request
import time
from fontTools.ttLib import TTFont
import io
from concurrent.futures import ThreadPoolExecutor
dest = ROOT / 'resources/fonts/source-han-sans'
dest.mkdir(exist_ok=True)
headers = {'User-Agent': 'Codex-font-resource-intake'}

def fetch(url):
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=50) as response:
        return response.read()
repo = 'https://github.com/adobe-fonts/source-han-sans'
revision = '6c709ca72d3d7c46ab42ebecc1a26e7d69595a37'
files = ['LICENSE.txt', 'README.md'] + [f'OTF/SimplifiedChinese/SourceHanSansSC-{weight}.otf' for weight in ('Light', 'Regular', 'Medium', 'Bold', 'Heavy')]

def download(rel):
    path = dest / Path(rel).name
    source = f'https://raw.githubusercontent.com/adobe-fonts/source-han-sans/{revision}/{rel}'
    if not path.exists():
        for attempt in range(3):
            try:
                data = fetch(source)
                break
            except Exception:
                if attempt == 2:
                    raise
        assert len(data) > 1000
        if path.suffix == '.otf':
            TTFont(io.BytesIO(data))
        path.write_bytes(data)
    data = path.read_bytes()
    record = dict(path=str(path), url=source, bytes=len(data), sha256=sha(path), git_blob_computed=hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\x00' + data).hexdigest(), revision=revision, release='2.005R')
    if path.suffix == '.otf':
        font = TTFont(io.BytesIO(data))
        record.update(weight=font['OS/2'].usWeightClass, version=font['name'].getDebugName(5), family=font['name'].getDebugName(1), cmap_count=len(font.getBestCmap()))
    print(path.name, len(data), flush=True)
    return record
with ThreadPoolExecutor(max_workers=3) as pool:
    records = list(pool.map(download, files))
save(dest / '来源与校验.json', dict(repository=repo, revision=revision, files=records, api_note='GitHub contents API rate limited; official release tag resolved with git ls-remote; files from that exact commit via HTTPS. Computed hashes are not claimed as published checksums.'))
save(DURABLE / '字体下载记录.json', records)
log(_ptp_config.value('text_data_87e55c31c2'))
