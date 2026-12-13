# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""冠を持つ神の手 Unity: decode book/chapter/scenarios from the game Data folder.
Usage: crownbearer_unpack.py DATA_DIR CACHE_DIR
Dependency: UnityPy. Serialized layout is confirmed only for Unity 6000.5.1f1.
"""
import argparse, json
from _lib.utage_crown import unpack
if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('data_dir')
    ap.add_argument('cache_dir')
    a = ap.parse_args()
    print(json.dumps(unpack(a.data_dir, a.cache_dir), ensure_ascii=False))
