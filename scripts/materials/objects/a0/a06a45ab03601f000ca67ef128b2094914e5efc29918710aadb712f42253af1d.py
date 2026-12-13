# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""今宵、妖しい口づけを ～雅・京牙・沙門編～（Switch）：日文正文与选项。"""
import argparse
from pathlib import Path
from _lib.koyoi_extract import extract as _extract, verify_edition as _verify_edition

def extract(src, out, audit=None, dlc=None):
    return _extract(src, out, audit, dlc, edition='miyabi')

def verify_edition(src):
    return _verify_edition(src, edition='miyabi')

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('romfs', type=Path)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--audit', type=Path)
    p.add_argument('--dlc-romfs', type=Path, help='matched independent DLC SCB resource directory')
    a = p.parse_args()
    extract(a.romfs, a.out, a.audit, a.dlc_romfs)
if __name__ == '__main__':
    main()
