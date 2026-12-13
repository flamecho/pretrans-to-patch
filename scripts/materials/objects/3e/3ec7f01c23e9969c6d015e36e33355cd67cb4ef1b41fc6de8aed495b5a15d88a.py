"""Inspect only selected Shinigami signatures using process query/read access."""
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '_sully_layout_review'))
from inspect_eden_memory import Reader
WORK = ROOT / _ptp_config.value('input_3a4f72b162')

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('pid', type=int)
    args = parser.parse_args()
    native = (WORK / 'main.flat').read_bytes()
    offset = 342752
    signature = native[offset:offset + 48]
    reader = Reader(args.pid)
    hits = []
    try:
        regions = reader.regions()
        candidates = sorted((r for r in regions if r['type'] != 16777216 and r['size'] >= 1048576), key=lambda r: r['size'], reverse=True)
        print('MAPS', json.dumps([{**r, 'base': hex(r['base']), 'allocation': hex(r['allocation'])} for r in candidates[:18]]), flush=True)
        scanned = 0
        for region in candidates:
            runs = reader.resident_runs(region)
            print('REGION', hex(region['base']), 'resident', sum((n for a, n in runs)), flush=True)
            for start, length in runs:
                tail = b''
                for position in range(0, length, 4 << 20):
                    raw = reader.read(start + position, min(4 << 20, length - position))
                    scanned += len(raw)
                    data = tail + raw
                    at = 0
                    while True:
                        found = data.find(signature, at)
                        if found < 0:
                            break
                        base = start + position - len(tail) + found - offset
                        row = {'host_base': hex(base)}
                        for address, label in ((495648, 'confirm'), (444591, 'native_default_name'), (495482, 'return_to_title'), (532572, 'dictionary_first_record')):
                            blob = reader.read(base + address, 100)
                            row[label] = {'bytes': blob.hex(), 'utf8': blob.split(b'\x00', 1)[0].decode('utf-8', 'replace')}
                        row['unicode_global_bytes'] = reader.read(base + 79270444, 8).hex()
                        row['font_name_literal'] = reader.read(base + 479678, 64).hex()
                        if row not in hits:
                            hits.append(row)
                            print('HIT', json.dumps(row, ensure_ascii=False), flush=True)
                        at = found + 1
                    tail = data[-128:]
            if hits:
                break
        proof = {'pid': args.pid, 'bytes_scanned': scanned, 'hits': hits, 'access': 'PROCESS_QUERY_INFORMATION|PROCESS_VM_READ', 'runtime_inspection': True}
        folder = WORK / 'live_20261122'
        folder.mkdir(exist_ok=True)
        (folder / 'native_loading.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2), encoding='utf-8')
        print('DONE', scanned, len(hits), flush=True)
    finally:
        reader.close()
if __name__ == '__main__':
    main()
