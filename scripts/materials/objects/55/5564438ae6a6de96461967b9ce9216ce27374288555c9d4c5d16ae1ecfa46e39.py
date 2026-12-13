from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import concurrent.futures
import hashlib
import json
import subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parent / 'font_candidates'
BASE = 'https://raw.githubusercontent.com/google/fonts/main/ofl'
FAMILIES = {'ZCOOLXiaoWei': 'ZCOOLXiaoWei-Regular.ttf', 'ZCOOLKuaiLe': 'ZCOOLKuaiLe-Regular.ttf', 'ZCOOLQingKeHuangYou': 'ZCOOLQingKeHuangYou-Regular.ttf', 'MaShanZheng': 'MaShanZheng-Regular.ttf'}

def fetch(family: str, filename: str) -> dict[str, object]:
    folder = ROOT / family
    folder.mkdir(exist_ok=True)
    target = folder / filename
    url = f'{BASE}/{family.lower()}/{filename}'
    if not target.is_file() or target.stat().st_size == 0:
        result = subprocess.run(['curl.exe', '-L', '--fail', '--retry', '3', '--connect-timeout', '20', '--max-time', '1800', '-sS', '-o', str(target), url], text=True, capture_output=True, encoding='utf-8', errors='replace')
        if result.returncode:
            target.unlink(missing_ok=True)
            raise RuntimeError(result.stderr[-1000:])
    license_path = folder / 'OFL.txt'
    license_url = f'{BASE}/{family.lower()}/OFL.txt'
    license_result = subprocess.run(['curl.exe', '-L', '--fail', '--retry', '3', '--connect-timeout', '20', '--max-time', '300', '-sS', '-o', str(license_path), license_url], text=True, capture_output=True, encoding='utf-8', errors='replace')
    if license_result.returncode:
        license_path.unlink(missing_ok=True)
        raise RuntimeError(license_result.stderr[-1000:])
    return {'family': family, 'file': str(target), 'bytes': target.stat().st_size, 'sha256': hashlib.sha256(target.read_bytes()).hexdigest(), 'url': url, 'license_file': str(license_path), 'license_bytes': license_path.stat().st_size, 'license_url': license_url}

def main() -> None:
    items = [(family, filename) for family, filename in FAMILIES.items()]
    results: list[dict[str, object]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(fetch, family, filename): family for family, filename in items}
        for future in concurrent.futures.as_completed(futures):
            family = futures[future]
            try:
                item = future.result()
                print(f"Downloaded {family}: {item['bytes']} bytes", flush=True)
                results.append(item)
            except Exception as exc:
                print(f'FAILED {family}: {type(exc).__name__}: {exc}', flush=True)
                results.append({'family': family, 'error': str(exc)})
    report_path = ROOT / 'google_font_download_report.json'
    report_path.write_text(json.dumps({'downloads': results}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(str(report_path), flush=True)
if __name__ == '__main__':
    main()
