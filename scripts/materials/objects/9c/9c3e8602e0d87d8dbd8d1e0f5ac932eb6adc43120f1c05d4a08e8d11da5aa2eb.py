"""Verify native-font preview candidates against official Adobe repository blobs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen
import hashlib
import json
WORK = Path(__file__).resolve().parent
SHARED = Path(_ptp_config.value('input_58d4e09ab4'))
DEST = SHARED / 'Shinobi_NS_candidates_20261205'

def download(url):
    request = Request(url, headers={'User-Agent': 'Local-VN-Font-Provenance'})
    with urlopen(request, timeout=35) as response:
        return response.read()

def blob_sha(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode('ascii') + b'\x00' + raw).hexdigest()

def acquire(job):
    repo, tag, commit, relative = job
    metadata_url = f'https://api.github.com/repos/adobe-fonts/{repo}/contents/{relative}?ref={commit}'
    identity = json.loads(download(metadata_url))
    assert identity['type'] == 'file' and identity['size'] > 0
    target = DEST / repo / Path(relative).name
    raw, mode, cache_path = (None, 'official_download', None)
    candidates = [target] if target.exists() else []
    candidates += [p for p in SHARED.rglob(target.name) if p != target]
    for cached in candidates:
        if cached.stat().st_size == identity['size']:
            trial = cached.read_bytes()
            if blob_sha(trial) == identity['sha']:
                raw, mode, cache_path = (trial, 'official_blob_verified_shared_cache', str(cached))
                break
    url = f'https://raw.githubusercontent.com/adobe-fonts/{repo}/{commit}/{relative}'
    if raw is None:
        raw = download(url)
    assert len(raw) == identity['size'] and blob_sha(raw) == identity['sha'], relative
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        assert target.read_bytes() == raw
    else:
        target.write_bytes(raw)
    return {'file': str(target), 'repository': f'https://github.com/adobe-fonts/{repo}', 'tag': tag, 'commit': commit, 'source_path': relative, 'metadata_url': metadata_url, 'download_url': url, 'git_blob_sha1': identity['sha'], 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw), 'acquisition': mode, 'cache_path': cache_path}

def main():
    jobs, commits = ([], {})
    for repo, tag, weights in (('source-han-serif', '2.003R', ('Regular', 'Medium', 'SemiBold', 'Bold')), ('source-han-sans', '2.005R', ('Regular', 'Medium', 'Bold'))):
        commit_url = f'https://api.github.com/repos/adobe-fonts/{repo}/commits/{tag}'
        commit = json.loads(download(commit_url))['sha']
        commits[repo] = {'tag': tag, 'commit': commit, 'verified_from': commit_url}
        stem = 'SourceHanSerifSC' if repo.endswith('serif') else 'SourceHanSansSC'
        paths = ['LICENSE.txt', 'README.md'] + [f'OTF/SimplifiedChinese/{stem}-{weight}.otf' for weight in weights]
        jobs.extend(((repo, tag, commit, path) for path in paths))
    with ThreadPoolExecutor(max_workers=3) as pool:
        files = list(pool.map(acquire, jobs))
    result = {'purpose': 'Original-style ten-glyph sample preview; not yet approved or used in a patch', 'license': 'SIL Open Font License 1.1', 'commits': commits, 'files': files}
    text = json.dumps(result, ensure_ascii=False, indent=2) + '\n'
    DEST.mkdir(parents=True, exist_ok=True)
    (DEST / '来源与校验.json').write_text(text, encoding='utf-8')
    (WORK / 'font_sources.json').write_text(text, encoding='utf-8')
    print(json.dumps({'destination': str(DEST), 'verified_files': len(files), 'fonts': [Path(row['file']).name for row in files if row['file'].endswith('.otf')], 'commits': commits}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
