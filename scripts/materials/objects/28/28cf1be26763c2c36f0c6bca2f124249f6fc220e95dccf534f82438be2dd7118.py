# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract Japanese story/choices from Manege Switch 1.0.4 external Qoo.Ks scripts."""
import argparse
import hashlib
import json
from pathlib import Path
from _lib.manege_ks import extract

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ks', required=True, type=Path, help='effective Data/StreamingAssets/ks directory')
    parser.add_argument('--out', required=True, type=Path, help='UTF-8 BOM text output')
    parser.add_argument('--audit', type=Path, help='optional task-temporary source maps and summary directory')
    args = parser.parse_args()
    records, excluded, summary, file_stats = extract(args.ks)
    data = ('\ufeff' + '\n'.join((r['text'] for r in records)) + '\n').encode('utf-8')
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(data)
    summary.update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    if args.audit:
        args.audit.mkdir(parents=True, exist_ok=True)
        for name, value in (('records', records), ('excluded', excluded), ('summary', summary), ('file_stats', file_stats)):
            (args.audit / (name + '.json')).write_text(json.dumps(value, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps(summary, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
