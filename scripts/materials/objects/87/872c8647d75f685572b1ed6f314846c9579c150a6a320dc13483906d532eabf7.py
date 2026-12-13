from __future__ import annotations
import hashlib
import json
import zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent / 'font_candidates'

def extract_exact(zip_name: str, prefix: str, names: set[str]) -> list[dict[str, object]]:
    archive_path = ROOT / zip_name
    destination = ROOT / prefix
    destination.mkdir(exist_ok=True)
    files = []
    with zipfile.ZipFile(archive_path) as archive:
        bad = archive.testzip()
        if bad:
            raise ValueError(f'Bad CRC in {zip_name}: {bad}')
        for entry in archive.infolist():
            name = Path(entry.filename).name
            if name not in names:
                continue
            target = destination / name
            with archive.open(entry) as source, target.open('wb') as output:
                while (chunk := source.read(1024 * 1024)):
                    output.write(chunk)
            files.append({'name': name, 'bytes': target.stat().st_size, 'sha256': hashlib.sha256(target.read_bytes()).hexdigest()})
    missing = sorted(names - {str(item['name']) for item in files})
    if missing:
        raise ValueError(f'Expected members missing from {zip_name}: {missing}')
    return files

def extract_marker_gothic() -> list[dict[str, object]]:
    archive_path = ROOT / 'LXGW-MarkerGothic-v1.012.zip'
    destination = ROOT / 'LXGW-MarkerGothic-v1.012'
    destination.mkdir(exist_ok=True)
    files = []
    with zipfile.ZipFile(archive_path) as archive:
        bad = archive.testzip()
        if bad:
            raise ValueError(f'Bad CRC in {archive_path.name}: {bad}')
        for entry in archive.infolist():
            normalized = entry.filename.replace('\\', '/')
            if normalized.endswith('/fonts/gf/LXGWMarkerGothic-Regular.ttf'):
                name = 'LXGWMarkerGothic-GF-Regular.ttf'
            elif normalized.endswith('/fonts/ttf/LXGWMarkerGothic-Regular.ttf'):
                name = 'LXGWMarkerGothic-TTF-Regular.ttf'
            elif normalized.endswith('/OFL.txt'):
                name = 'OFL.txt'
            else:
                continue
            target = destination / name
            with archive.open(entry) as source, target.open('wb') as output:
                while (chunk := source.read(1024 * 1024)):
                    output.write(chunk)
            files.append({'name': name, 'bytes': target.stat().st_size, 'sha256': hashlib.sha256(target.read_bytes()).hexdigest()})
    if not {'LXGWMarkerGothic-GF-Regular.ttf', 'LXGWMarkerGothic-TTF-Regular.ttf', 'OFL.txt'} <= {str(item['name']) for item in files}:
        raise ValueError('Marker Gothic package lacks an expected font/license member')
    return files

def main() -> None:
    report = {'marker_gothic': extract_marker_gothic(), 'gensen_rounded_tc': extract_exact('GenSenRounded2TC-v2.100.zip', 'GenSenRounded2TC-v2.100', {'GenSenRounded2TC-R.otf', 'GenSenRounded2TC-M.otf', 'SIL_Open_Font_License_1.1.txt'})}
    output = ROOT / 'extracted_font_packages.json'
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
