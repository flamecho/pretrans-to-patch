from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import concurrent.futures
import hashlib
import json
import math
import subprocess
import zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent / 'font_candidates'
CHUNK = 1024 * 1024
ASSETS = [{'name': 'ChillRoundM_v1.805.zip', 'url': 'https://github.com/Warren2060/ChillRound/releases/download/v1.805/ChillRoundM_v1.805.zip', 'bytes': 7019202, 'sha256': '197018fdce5436fc99d8874d32c5b4702b2cc595006d2d341fb3542b6b5779bd'}, {'name': 'ChillRoundF_v3.200.zip', 'url': 'https://github.com/Warren2060/ChillRound/releases/download/v3.200/ChillRoundF_v3.200.zip', 'bytes': 16641262, 'sha256': None}]

def fetch_chunk(asset: dict[str, object], index: int) -> tuple[str, int, Path]:
    start = index * CHUNK
    end = min(int(asset['bytes']), start + CHUNK) - 1
    stem = Path(str(asset['name'])).stem
    path = ROOT / f'{stem}.chunk{index:02d}'
    expected = end - start + 1
    if path.is_file() and path.stat().st_size == expected:
        return (str(asset['name']), index, path)
    subprocess.run(['curl.exe', '-L', '--fail', '--retry', '5', '--retry-all-errors', '--connect-timeout', '20', '--max-time', '600', '--range', f'{start}-{end}', '-sS', '-o', str(path), str(asset['url'])], check=True, capture_output=True, text=True)
    if path.stat().st_size != expected:
        raise ValueError(f"{asset['name']} chunk {index}: {path.stat().st_size} != {expected}")
    return (str(asset['name']), index, path)

def extract(path: Path) -> dict[str, object]:
    out_dir = ROOT / path.stem
    out_dir.mkdir(exist_ok=True)
    members = []
    with zipfile.ZipFile(path) as archive:
        bad = archive.testzip()
        if bad:
            raise ValueError(f'Bad ZIP CRC: {bad}')
        for entry in archive.infolist():
            if entry.is_dir():
                continue
            name = Path(entry.filename).name
            if name in {'', '.', '..'}:
                continue
            destination = out_dir / name
            with archive.open(entry) as source, destination.open('wb') as target:
                target.write(source.read())
            members.append({'name': name, 'bytes': destination.stat().st_size, 'sha256': hashlib.sha256(destination.read_bytes()).hexdigest()})
    return {'zip': path.name, 'extract_to': str(out_dir), 'members': members}

def main() -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    jobs = []
    counts = {}
    for asset in ASSETS:
        count = math.ceil(int(asset['bytes']) / CHUNK)
        counts[str(asset['name'])] = count
        jobs.extend(((asset, index) for index in range(count)))
    chunks: dict[str, dict[int, Path]] = {str(asset['name']): {} for asset in ASSETS}
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(fetch_chunk, asset, index) for asset, index in jobs]
        for future in concurrent.futures.as_completed(futures):
            name, index, path = future.result()
            chunks[name][index] = path
            print(f'{name}: chunk {index + 1}/{counts[name]}', flush=True)
    downloads = []
    archives = []
    for asset in ASSETS:
        name = str(asset['name'])
        target = ROOT / name
        digest = hashlib.sha256()
        with target.open('wb') as output:
            for index in range(counts[name]):
                part = chunks[name][index]
                with part.open('rb') as source:
                    while (data := source.read(1024 * 1024)):
                        output.write(data)
                        digest.update(data)
                part.unlink()
        actual = digest.hexdigest()
        expected = asset['sha256']
        if expected and actual != expected:
            raise ValueError(f'Published SHA-256 mismatch for {name}: {actual}')
        download = {'file': name, 'bytes': target.stat().st_size, 'sha256': actual, 'release_sha256_verified': bool(expected), 'url': asset['url']}
        downloads.append(download)
        archives.append(extract(target))
        print(f'Verified and extracted {name}: {actual}', flush=True)
    report = {'downloads': downloads, 'archives': archives}
    (ROOT / 'chillround_download_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
