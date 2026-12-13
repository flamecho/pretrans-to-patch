"""Read only the running Eden's GHP code and selected visible text."""
import _ptp_source_config_e4007157ff as _ptp_config
import sys
from pathlib import Path
import json
import argparse
import struct
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '_sully_layout_review'))
from inspect_eden_memory import Reader

def main():
    p = argparse.ArgumentParser()
    p.add_argument('pid', type=int)
    args = p.parse_args()
    out = ROOT / _ptp_config.value('input_17cf1c8400')
    out.mkdir(exist_ok=True)
    image = (ROOT / _ptp_config.value('input_7893331037')).read_bytes()
    patched = (ROOT / _ptp_config.value('input_15758facaa')).read_bytes()
    signature_at = 302880
    needles = [('main', image[signature_at:signature_at + 32]), ('visible_text', '~GH~「那是我自己的事吧」'.encode()), ('visible_long', '~GH~其实我自己在了解私下的他时也相当吃惊。'.encode())]
    reader = Reader(args.pid)
    hits = []
    scanned = 0
    try:
        regions = reader.regions()
        for r in sorted((r for r in regions if r['type'] != 16777216 and r['size'] >= 1048576), key=lambda r: r['size'], reverse=True):
            runs = reader.resident_runs(r)
            print('REGION', hex(r['base']), sum((n for _, n in runs)) // 1048576, 'resident MB', flush=True)
            for base, size in runs:
                tail = b''
                for off in range(0, size, 4 * 1048576):
                    blob = reader.read(base + off, min(4 * 1048576, size - off))
                    scanned += len(blob)
                    data = tail + blob
                    start = base + off - len(tail)
                    for label, needle in needles:
                        pos = data.find(needle)
                        while pos >= 0:
                            address = start + pos
                            row = dict(kind=label, address=address)
                            if label == 'main':
                                module = address - signature_at
                                row['module_host_base'] = module
                                row['patch_sites'] = {}
                                for site in (1110704, 1108352, 302916, 362636):
                                    raw = reader.read(module + site, 16)
                                    row['patch_sites'][hex(site)] = dict(actual=raw.hex(), expected=patched[site:site + 16].hex())
                            else:
                                row['text'] = reader.read(address, 2048).split(b'\x00', 1)[0].decode('utf-8', errors='replace')
                            hits.append(row)
                            print('HIT', json.dumps(row, ensure_ascii=False), flush=True)
                            pos = data.find(needle, pos + 1)
                    tail = data[-256:]
            if any((h['kind'] == 'main' for h in hits)) and any((h['kind'] == 'visible_text' for h in hits)):
                break
        proof = dict(pid=args.pid, bytes_scanned=scanned, hits=hits, inspection='PROCESS_QUERY_INFORMATION|PROCESS_VM_READ only')
        (out / 'live_memory_audit.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2), 'utf-8')
        print('DONE', scanned, len(hits), flush=True)
    finally:
        reader.close()
if __name__ == '__main__':
    main()
