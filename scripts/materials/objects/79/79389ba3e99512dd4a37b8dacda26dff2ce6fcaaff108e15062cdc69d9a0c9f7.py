from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
import concurrent.futures
import hashlib
import http.client
import json
import os
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
DEST = Path(__file__).resolve().parent / 'font_candidates' / 'user_selected_20261203'
CHUNK_SIZE = 1024 * 1024
WORKERS = 8
ASSETS = {'LXGW975HeiSC-300W.ttf': 'https://github.com/lxgw/975Hei/releases/download/26.06.20/LXGW975HeiSC-300W.ttf', 'LXGW975HeiSC-400W.ttf': 'https://github.com/lxgw/975Hei/releases/download/26.06.20/LXGW975HeiSC-400W.ttf', 'LXGW975HeiSC-500W.ttf': 'https://github.com/lxgw/975Hei/releases/download/26.06.20/LXGW975HeiSC-500W.ttf', 'LXGW975HeiSC-700W.ttf': 'https://github.com/lxgw/975Hei/releases/download/26.06.20/LXGW975HeiSC-700W.ttf', 'LXGW975YuanSC-400W.ttf': 'https://github.com/lxgw/975Yuan/releases/download/26.07.26/LXGW975YuanSC-400W.ttf', 'LXGW975YuanSC-500W.ttf': 'https://github.com/lxgw/975Yuan/releases/download/26.07.26/LXGW975YuanSC-500W.ttf', 'LXGW975YuanSC-700W.ttf': 'https://github.com/lxgw/975Yuan/releases/download/26.07.26/LXGW975YuanSC-700W.ttf', 'NanoMyongWenFangSong-v1.11.ttf': 'https://github.com/Hansha2011/NanoMyongWenFangSong/releases/download/v1.11/base.ttf'}
HEADERS = {'User-Agent': 'Mozilla/5.0 (Codex font preview audit)'}

def request(url: str, *, method: str='GET', headers: dict | None=None):
    request_headers = dict(HEADERS)
    if headers:
        request_headers.update(headers)
    req = urllib.request.Request(url, method=method, headers=request_headers)
    return urllib.request.urlopen(req, timeout=90)

def head_info(url: str) -> dict:
    for attempt in range(1, 5):
        try:
            with request(url, method='HEAD') as response:
                length = int(response.headers.get('Content-Length', '0'))
                if length <= 0:
                    raise RuntimeError(f'Missing Content-Length for {response.url}')
                ranges = response.headers.get('Accept-Ranges', '').lower()
                return {'url': response.url, 'length': length, 'etag': response.headers.get('ETag'), 'last_modified': response.headers.get('Last-Modified'), 'accept_ranges': ranges}
        except (OSError, urllib.error.URLError, http.client.IncompleteRead) as exc:
            if attempt >= 4:
                raise
            print(f'Retrying HEAD {url} after attempt {attempt}: {exc}', flush=True)
            time.sleep(attempt)
    raise AssertionError('HEAD retry loop should have returned or raised')

def fetch_range(asset: dict, start: int, end: int, attempt: int=1) -> bytes:
    headers = {'Range': f'bytes={start}-{end}'}
    if asset.get('etag'):
        headers['If-Range'] = asset['etag']
    try:
        with request(asset['url'], headers=headers) as response:
            status = response.status
            content_range = response.headers.get('Content-Range', '')
            etag = response.headers.get('ETag')
            data = response.read()
        expected_range = f"bytes {start}-{end}/{asset['length']}"
        if status != 206:
            raise RuntimeError(f'Expected HTTP 206; received {status}')
        if content_range.strip() != expected_range:
            raise RuntimeError(f'Invalid Content-Range {content_range!r}; expected {expected_range!r}')
        if len(data) != end - start + 1:
            raise RuntimeError(f'Range length {len(data)}; expected {end - start + 1}')
        if asset.get('etag') and etag and (etag != asset['etag']):
            raise RuntimeError(f"ETag changed from {asset['etag']} to {etag}")
        return data
    except (OSError, urllib.error.URLError, http.client.IncompleteRead, RuntimeError) as exc:
        if attempt >= 4:
            raise
        print(f"Retrying {asset['name']} bytes {start}-{end} after attempt {attempt}: {exc}", flush=True)
        time.sleep(attempt)
        return fetch_range(asset, start, end, attempt + 1)

def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        while (chunk := stream.read(1024 * 1024)):
            digest.update(chunk)
    return digest.hexdigest()

def download_one(name: str, url: str, probe_only: bool) -> dict:
    asset = head_info(url)
    asset['name'] = name
    if probe_only:
        start = 0
        end = min(CHUNK_SIZE - 1, asset['length'] - 1)
        fetched = fetch_range(asset, start, end)
        return {**asset, 'probe_status': 206, 'probe_bytes': len(fetched), 'verified_content_range': f"bytes {start}-{end}/{asset['length']}"}
    DEST.mkdir(parents=True, exist_ok=True)
    target = DEST / name
    preserved_partial = None
    if target.exists():
        if target.stat().st_size == asset['length']:
            return {**asset, 'sha256': sha256(target), 'reused_complete_file': True}
        preserved_partial = target.with_name(target.name + '.incomplete')
        if preserved_partial.exists():
            raise RuntimeError(f'Both incomplete target and preservation path exist: {target}, {preserved_partial}')
        target.rename(preserved_partial)
    ranges = [(start, min(start + CHUNK_SIZE - 1, asset['length'] - 1)) for start in range(0, asset['length'], CHUNK_SIZE)]
    print(f"Downloading {name}: {asset['length']} bytes in {len(ranges)} verified HTTP ranges", flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=WORKERS) as executor:
        chunks = list(executor.map(lambda pair: fetch_range(asset, pair[0], pair[1]), ranges))
    if sum(map(len, chunks)) != asset['length']:
        raise RuntimeError(f'Byte count mismatch while downloading {name}')
    fd, temp_name = tempfile.mkstemp(prefix=f'.{name}.', suffix='.part', dir=DEST)
    temp = Path(temp_name)
    try:
        with os.fdopen(fd, 'wb') as output:
            for chunk in chunks:
                output.write(chunk)
            output.flush()
            os.fsync(output.fileno())
        if temp.stat().st_size != asset['length']:
            raise RuntimeError(f'Final length mismatch for {name}')
        os.replace(temp, target)
    finally:
        if temp.exists():
            temp.unlink()
    return {**asset, 'sha256': sha256(target), 'reused_complete_file': False, 'preserved_partial': str(preserved_partial) if preserved_partial else None}

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--probe-only', action='store_true')
    parser.add_argument('--names', nargs='*', choices=sorted(ASSETS))
    args = parser.parse_args()
    selected = args.names or list(ASSETS)
    results = []
    for name in selected:
        result = download_one(name, ASSETS[name], args.probe_only)
        results.append(result)
        print(json.dumps({'name': name, 'length': result['length'], 'etag': result.get('etag'), 'sha256': result.get('sha256'), 'probe_status': result.get('probe_status'), 'probe_bytes': result.get('probe_bytes'), 'reused_complete_file': result.get('reused_complete_file')}, ensure_ascii=False), flush=True)
    if not args.probe_only:
        report_path = DEST / 'download_manifest.json'
        report_path.write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(f'manifest={report_path}', flush=True)
if __name__ == '__main__':
    main()
