"""Read and unpack the supplied self-extracting archive without executing it."""
import _ptp_source_config_e4007157ff as _ptp_config
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
WORK = Path(__file__).resolve().parent
SOURCE = Path(_ptp_config.value('input_3225d2affe'))
REPORT = WORK.parent / '解析报告' / '[JP]ジャンのためなら世界を壊す_提取记录_20261211'
SEVEN = _ptp_config.value('input_c4aed51beb')

def digest(path):
    h = sha256()
    with path.open('rb') as f:
        for data in iter(lambda: f.read(4 * 1024 * 1024), b''):
            h.update(data)
    return h.hexdigest()

def command(args, name):
    p = subprocess.run([SEVEN, *args], capture_output=True)
    (REPORT / name).write_bytes(p.stdout + p.stderr)
    print(name, 'returncode', p.returncode, flush=True)
    return (p.returncode, p.stdout.decode('utf-8', 'strict'))

def main():
    REPORT.mkdir(exist_ok=True)
    meta = {'source': str(SOURCE), 'bytes': SOURCE.stat().st_size, 'sha256': digest(SOURCE), 'scope': 'Japanese narrative reading extraction; no OCR or game execution', 'output': str(WORK.parent / '提取结果' / '[JP]ジャンのためなら世界を壊す.txt'), 'work': str(WORK), 'status': 'in_progress'}
    (REPORT / 'checkpoint.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')
    code, listing = command(['l', '-slt', '-sccUTF-8', '--', str(SOURCE)], 'outer_listing.txt')
    assert code == 0
    print(json.dumps(meta, ensure_ascii=False, indent=2), flush=True)
    code, _ = command(['x', '-y', '-sccUTF-8', f"-o{WORK / 'outer'}", '--', str(SOURCE)], 'outer_extract.log')
    assert code == 0
    isos = list((WORK / 'outer').rglob('*.ISO'))
    assert len(isos) == 1
    iso = isos[0]
    assert iso.stat().st_size == 616478720
    meta['iso'] = {'path': str(iso), 'bytes': iso.stat().st_size, 'sha256': digest(iso)}
    code, listing = command(['l', '-slt', '-sccUTF-8', '--', str(iso)], 'iso_listing.txt')
    meta['iso_listing_returncode'] = code
    (REPORT / 'checkpoint.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')
    print(listing[:24000], flush=True)
if __name__ == '__main__':
    main()
