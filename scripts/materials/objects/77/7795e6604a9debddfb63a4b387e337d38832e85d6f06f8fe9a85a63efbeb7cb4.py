from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import concurrent.futures
import hashlib
import json
import urllib.request
import zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent / 'font_candidates'
ASSETS = [{'name': 'LXGW-MarkerGothic-v1.012.zip', 'url': 'https://github.com/lxgw/LxgwMarkerGothic/releases/download/v1.012/LxgwMarkerGothic-v1.012.zip', 'sha256': 'a1cdbc3471db7390f2358ce18db173aa21906f67652434bf9beae61911201da1'}, {'name': 'Yozai-Medium-v0.868.ttf', 'url': 'https://github.com/lxgw/yozai-font/releases/download/v0.868/Yozai-Medium.ttf', 'sha256': '05f50f252b45197d0d6148a4abc3e37c7cd4cfdf03c955b57c25d53d924f835f'}, {'name': 'Yozai-Light-v0.868.ttf', 'url': 'https://github.com/lxgw/yozai-font/releases/download/v0.868/Yozai-Light.ttf', 'sha256': '0efc843308810c04ec394d8af27d0871ada3a9cc4860a226abde88a1bc67b3bd'}, {'name': 'Xiaolai-v3.126.ttf', 'url': 'https://github.com/lxgw/kose-font/releases/download/v3.126/Xiaolai-Regular.ttf', 'sha256': 'e2f68daf0e72777a8cf58bc83de1b98634b251e537ddbfca24b0ae50d1802da2'}, {'name': 'GenSenRounded2TC-v2.100.zip', 'url': 'https://github.com/ButTaiwan/gensen-font/releases/download/v2.100/GenSenRounded2TC-otf.zip', 'sha256': None}]

def download(asset: dict[str, str | None]) -> dict[str, object]:
    target = ROOT / str(asset['name'])
    partial = target.with_suffix(target.suffix + '.part')
    request = urllib.request.Request(str(asset['url']), headers={'User-Agent': 'Codex-Open-Font-Comparison/1.0'})
    digest = hashlib.sha256()
    received = 0
    with urllib.request.urlopen(request, timeout=120) as response, partial.open('wb') as out:
        total = int(response.headers.get('Content-Length', '0'))
        while (chunk := response.read(1024 * 1024)):
            out.write(chunk)
            digest.update(chunk)
            received += len(chunk)
            if received % (8 * 1024 * 1024) < len(chunk):
                print(f"{asset['name']}: {received}/{total or '?'} bytes", flush=True)
    actual = digest.hexdigest()
    expected = asset['sha256']
    if expected and expected != actual:
        raise ValueError(f'SHA-256 mismatch for {target.name}: {actual} != {expected}')
    partial.replace(target)
    return {'file': target.name, 'bytes': received, 'sha256': actual, 'expected_sha256_verified': bool(expected), 'url': asset['url']}

def extract_zip(path: Path) -> dict[str, object]:
    target = ROOT / path.stem
    target.mkdir(exist_ok=True)
    with zipfile.ZipFile(path) as archive:
        bad = archive.testzip()
        if bad:
            raise ValueError(f'Corrupt ZIP member: {bad}')
        extracted = []
        for item in archive.infolist():
            if item.is_dir():
                continue
            out = target / Path(item.filename).name
            with archive.open(item) as source, out.open('wb') as dest:
                dest.write(source.read())
            extracted.append({'name': out.name, 'bytes': out.stat().st_size})
    return {'archive': path.name, 'members': extracted, 'extract_to': str(target)}

def main() -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, object]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        futures = {pool.submit(download, item): item for item in ASSETS}
        for future in concurrent.futures.as_completed(futures):
            asset = futures[future]
            try:
                result = future.result()
                print(f"Downloaded and verified {asset['name']}", flush=True)
                results.append(result)
            except Exception as exc:
                print(f"FAILED {asset['name']}: {type(exc).__name__}: {exc}", flush=True)
                results.append({'file': asset['name'], 'error': f'{type(exc).__name__}: {exc}', 'url': asset['url']})
    extracted = [extract_zip(ROOT / str(item['file'])) for item in results if item.get('file', '').endswith('.zip') and (ROOT / str(item['file'])).is_file()]
    report = {'downloads': results, 'archives': extracted}
    (ROOT / 'download_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
