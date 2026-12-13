# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract text-bearing files from the exported RomFS RAR, using its catalog."""
import argparse
import subprocess
from pathlib import Path
from _lib.ukkari import Catalog

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--sevenzip', type=Path, default=Path(__import__('os').environ.get('PRETRANS_PATH_BA9C36FC3B9E', '7z')))
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    output = args.work / 'source'
    base = [str(args.sevenzip), 'x', '-y', '-bso0', '-bsp0', '-sccUTF-8', str(args.archive), '-o' + str(output)]
    subprocess.run(base + ['-ir!catalog.json', '-ir!global-metadata.dat', '-ir!sharedassets0.assets'], check=True)
    catalogs = list(output.rglob('catalog.json'))
    if len(catalogs) != 1:
        raise ValueError('Expected exactly one Addressables catalog')
    root = catalogs[0].parents[3]
    catalog = Catalog(root)
    from _lib.tokuso import TABLES
    paths = {p for p in catalog.ids if p.endswith('ja.nani')} | TABLES
    names = catalog.bundles(paths)
    includes = args.work / 'text_bundles.txt'
    includes.write_text('\n'.join(('*' + name for name in names)) + '\n', encoding='utf-8')
    subprocess.run(base + ['-ir@' + str(includes)], check=True)
    print(str(root))
if __name__ == '__main__':
    main()
