raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import json, struct, sys, collections
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from source_inventory import *
from _lib.dd_utage import parse_book, R
import UnityPy

def main():
    env = UnityPy.load(str(ROOT / 'romfs_v102/Data/sharedassets1.assets'))
    for o in env.objects:
        if o.path_id not in (2957, 2962, 3034):
            continue
        b = o.get_raw_data()
        bk = parse_book(b)
        r = R(b)
        r.p = bk['end'] - 8
        n = r.u32()
        idx = [r.u32() for _ in range(n)]
        print(o.path_id, bk['name'], 'cached indices', n, idx[:12], idx[-12:], 'next', r.p, b[r.p:r.p + 100].hex())
        ncache = r.u32()
        assert ncache == n
        cache = []
        for i in range(n):
            p = r.p
            ncols = r.u32()
            assert ncols <= 100
            cells = [r.s() for _ in range(ncols)]
            cache.append(cells)
            if i < 3:
                print('row?', p, ncols, cells, 'next', b[r.p:r.p + 20].hex())
        print('end', r.p, len(b), 'left', b[r.p:].hex())
        source = bk['sheets'][0]['rows']
        print('same row indexed', sum((source[j]['cells'] == c for j, c in zip(idx, cache))))
        print('same row sourceindex', sum((next((x['cells'] for x in source if x['index'] == j), None) == c for j, c in zip(idx, cache))))
        for j, c in list(zip(idx, cache))[:2]:
            print('index', j, 'src indexed', source[j], 'srcindex', next((x for x in source if x['index'] == j), None), 'cache', c)
if __name__ == '__main__':
    main()
