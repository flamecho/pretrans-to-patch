# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""从匹配的 UDF 光盘镜像抽取 Under the Moon ～つきいろ絵本～ 的 Rio.arc。"""
import argparse
import hashlib
from pathlib import Path
import struct
import sys
from udf import UDF
EXPECTED_SIZE = 1307339
EXPECTED_SHA256 = 'a45d382d30e33081e14d7b38ff4db90d6ae22dd0706ef8749c151f9084fab960'

def extract(source, output_dir):
    udf = UDF(str(source))
    matches = [(name, loc) for name, is_dir, loc in udf.walk() if not is_dir and name.casefold() == '/rio.arc']
    if len(matches) != 1:
        raise ValueError(f'Expected exactly one Rio.arc, found {len(matches)}')
    data = udf.read_file(matches[0][1])
    digest = hashlib.sha256(data).hexdigest()
    if len(data) != EXPECTED_SIZE or digest != EXPECTED_SHA256:
        raise ValueError(f'Unexpected Rio.arc build: size={len(data)}, sha256={digest}')
    output_dir.mkdir(parents=True, exist_ok=True)
    target = output_dir / 'Rio.arc'
    if target.exists():
        existing = target.read_bytes()
        if hashlib.sha256(existing).hexdigest() != EXPECTED_SHA256:
            raise FileExistsError(f'Refusing to overwrite a different file: {target}')
    else:
        target.write_bytes(data)
    print(f'Rio.arc {len(data)} bytes sha256={digest} -> {target}')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iso', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    extract(args.iso, args.out)
if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, struct.error) as error:
        print(f'ERROR: {error}', file=sys.stderr)
        raise SystemExit(1)
