"""Fetch official open font candidates with repository blob identity checks."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_895dfa7731 as _ptp_config
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from urllib.request import Request, urlopen
WORK = Path(__file__).resolve().parent
DEST = Path(_ptp_config.value('input_c122cbadfc'))
COMMIT = '6c709ca72d3d7c46ab42ebecc1a26e7d69595a37'
REPO = 'adobe-fonts/source-han-sans'
API = f'https://api.github.com/repos/{REPO}/contents/'
CACHE = Path(_ptp_config.value('input_cd6cabe9fe'))

def blob_sha(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode('ascii') + b'\x00' + raw).hexdigest()

def fetch(relative):

    def download(url):
        request = Request(url, headers={'User-Agent': 'Local-Translation-Font-Provenance'})
        with urlopen(request, timeout=40) as response:
            return response.read()
    identity = json.loads(download(API + relative + '?ref=' + COMMIT))
    assert identity['type'] == 'file' and identity['size'] > 0
    target = DEST / Path(relative).name
    source_mode = 'official_download'
    raw = None
    candidates = [target] if target.exists() else []
    candidates += [p for p in CACHE.rglob(target.name) if p != target]
    for cached in candidates:
        if cached.stat().st_size == identity['size']:
            sample = cached.read_bytes()
            if blob_sha(sample) == identity['sha']:
                raw = sample
                source_mode = 'official_blob_verified_shared_cache'
                break
    url = f'https://raw.githubusercontent.com/{REPO}/{COMMIT}/{relative}'
    if raw is None:
        raw = download(url)
    assert len(raw) == identity['size'] and blob_sha(raw) == identity['sha'], relative
    if target.exists():
        assert target.read_bytes() == raw
    else:
        target.write_bytes(raw)
    return {'file': str(target), 'repository': f'https://github.com/{REPO}', 'commit': COMMIT, 'source_path': relative, 'download_url': url, 'git_blob_sha1': identity['sha'], 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw), 'acquisition': source_mode}

def main():
    DEST.mkdir(parents=True, exist_ok=True)
    paths = ['LICENSE.txt', 'README.md'] + [f'OTF/SimplifiedChinese/SourceHanSansSC-{weight}.otf' for weight in ('Light', 'Regular', 'Medium', 'Bold', 'Heavy')]
    with ThreadPoolExecutor(max_workers=3) as pool:
        records = list(pool.map(fetch, paths))
    report = {'font_version': '2.005R', 'license': 'SIL Open Font License 1.1', 'selection_basis': 'Compare sans contours and separate weights to native NewRodin L/M/B/EB; preview only pending approval.', 'files': records}
    text = json.dumps(report, ensure_ascii=False, indent=2) + '\n'
    (DEST / '来源与校验.json').write_text(text, encoding='utf-8')
    (WORK / 'font_sources.json').write_text(text, encoding='utf-8')
    print(json.dumps({'saved_fonts': str(DEST), 'verified_files': len(records), 'methods': {r['source_path']: r['acquisition'] for r in records}}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
