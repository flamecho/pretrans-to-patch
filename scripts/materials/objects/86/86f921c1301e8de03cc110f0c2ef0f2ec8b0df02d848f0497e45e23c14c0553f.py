# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Export Captivation's Kiss text resources with TitleID and IVFC checks."""
import argparse
from pathlib import Path
from _lib.advrun_switch import unpack
TITLE_ID = '0100E92025CF4000'

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--keys', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    unpack(args.source, args.keys, args.out, title_id=TITLE_ID)
if __name__ == '__main__':
    main()
