from __future__ import annotations
import hashlib
import json
import struct
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main() -> None:
    record = ROOT / 'launcher' / 'romfs' / 'game'
    nro = ROOT / 'launcher' / 'bin' / 'miyako_forwarder.nro'
    if record.read_bytes() != bytes.fromhex('41555247010000000100000000000000'):
        raise SystemExit('launch record mismatch')
    data = nro.read_bytes()
    if data[16:20] != b'NRO0':
        raise SystemExit('NRO magic mismatch')
    title_id = '0x0548EABB35576000'
    result = {'nro': str(nro.relative_to(ROOT)), 'nro_bytes': len(data), 'nro_sha256': sha256(nro), 'nro_magic': data[16:20].decode('ascii'), 'launch_record_bytes': len(record.read_bytes()), 'launch_record': struct.unpack('<IIII', record.read_bytes()), 'corkdeck_title_id': title_id, 'runtime_tested': False}
    out = ROOT / 'evidence' / 'forwarder-build.json'
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
