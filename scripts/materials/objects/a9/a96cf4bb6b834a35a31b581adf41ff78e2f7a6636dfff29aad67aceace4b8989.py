# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract Katakoi Contrast collection of branch / Switch JP text and page mapping."""
import argparse
from pathlib import Path
from _lib.katakoi_tat import build
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('romfs', type=Path)
    p.add_argument('--out', required=True, type=Path)
    p.add_argument('--audit', required=True, type=Path)
    a = p.parse_args()
    build(a.romfs, a.out, a.audit)
