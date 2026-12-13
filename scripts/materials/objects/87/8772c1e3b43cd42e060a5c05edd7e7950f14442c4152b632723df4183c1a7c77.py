from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import concurrent.futures
import hashlib
import math
import subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parent / 'font_candidates'
URL = 'https://github.com/lxgw/LxgwMarkerGothic/releases/download/v1.012/LxgwMarkerGothic-v1.012.zip'
NAME = 'LXGW-MarkerGothic-v1.012.zip'
SIZE = 3988177
CHUNK = 1024 * 1024
SHA256 = 'a1cdbc3471db7390f2358ce18db173aa21906f67652434bf9beae61911201da1'

def fetch(index: int) -> tuple[int, Path, int]:
    start = index * CHUNK
    end = min(SIZE, start + CHUNK) - 1
    target = ROOT / f'{NAME}.chunk{index:02d}'
    subprocess.run(['curl.exe', '-L', '--fail', '--retry', '3', '--connect-timeout', '20', '--max-time', '600', '--range', f'{start}-{end}', '-sS', '-o', str(target), URL], check=True, capture_output=True, text=True)
    expected = end - start + 1
    actual = target.stat().st_size
    if actual != expected:
        raise ValueError(f'Chunk {index} length mismatch: {actual} != {expected}')
    return (index, target, actual)

def main() -> None:
    count = math.ceil(SIZE / CHUNK)
    chunks: dict[int, Path] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(fetch, i) for i in range(count)]
        for future in concurrent.futures.as_completed(futures):
            index, path, size = future.result()
            chunks[index] = path
            print(f'Marker Gothic download chunk {index + 1}/{count}: {size} bytes', flush=True)
    target = ROOT / NAME
    digest = hashlib.sha256()
    with target.open('wb') as out:
        for index in range(count):
            with chunks[index].open('rb') as part:
                while (data := part.read(1024 * 1024)):
                    out.write(data)
                    digest.update(data)
    actual = digest.hexdigest()
    if actual != SHA256:
        raise ValueError(f'Release SHA-256 mismatch: {actual}')
    for part in chunks.values():
        part.unlink()
    print(f'Verified {target}: {SIZE} bytes SHA-256 {actual}', flush=True)
if __name__ == '__main__':
    main()
