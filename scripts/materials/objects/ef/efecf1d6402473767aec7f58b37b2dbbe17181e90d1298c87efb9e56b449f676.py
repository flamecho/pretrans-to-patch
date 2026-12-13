# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""批量驱动 hanayoi_extract.py：多脚本合并成一份成品（一次点击 = 一行）。"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _lib import hanayoi_extract as H

def main():
    srcs = sys.argv[1].split(',')
    out = sys.argv[2]
    lines = []
    for f in srcs:
        ls, _ = H.parse_boxes(open(f, 'rb').read())
        lines.extend((t for t in ls if t.strip()))
    with open(out, 'w', encoding='utf-8-sig', newline='\n') as fh:
        fh.write('\n'.join(lines) + '\n')
    print('lines:', len(lines))
if __name__ == '__main__':
    main()
