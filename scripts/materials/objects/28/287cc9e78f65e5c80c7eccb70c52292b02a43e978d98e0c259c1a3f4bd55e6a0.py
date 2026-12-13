# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract Train of Afterlife 2.0 story, endings, choices and narrative extras."""
import argparse
import hashlib
import json
from pathlib import Path
from _lib.train_afterlife import extract

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source', type=Path)
    ap.add_argument('output', type=Path)
    ap.add_argument('--sevenzip', type=Path, default=Path(__import__('os').environ.get('PRETRANS_PATH_BA9C36FC3B9E', '7z')))
    ap.add_argument('--summary', type=Path)
    ap.add_argument('--layout-map', type=Path)
    args = ap.parse_args()
    lines, summary = extract(args.source, args.sevenzip)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text('\n'.join(lines) + '\n', encoding='utf-8-sig', newline='\n')
    summary.update(output_bytes=args.output.stat().st_size, output_sha256=hashlib.sha256(args.output.read_bytes()).hexdigest())
    for path, data in ((args.summary, summary), (args.layout_map, summary['layout'])):
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps({k: v for k, v in summary.items() if k not in ('mapping', 'layout', 'text_classifications', 'placement_classifications', 'phase_menu_calls')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
