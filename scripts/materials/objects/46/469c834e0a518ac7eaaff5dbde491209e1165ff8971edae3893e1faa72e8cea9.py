# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Export verified Katakoi Contrast Switch scripts and display configuration."""
import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import tlicolity_unpack as shared
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--keys', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    shared.TITLE = '01007FD00DB20000'
    shared.unpack(args.source, args.keys, args.out)
