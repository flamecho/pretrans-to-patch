# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract 最後の恋、僕にください text resources from its exported RomFS RAR."""
import argparse
import subprocess
from pathlib import Path
from _lib.ukkari import Catalog
from _lib.saigonokoi import TABLES, SCRIPT

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--sevenzip', type=Path, default=Path(__import__('os').environ.get('PRETRANS_PATH_BA9C36FC3B9E', '7z')))
    args = parser.parse_args()
    output = args.work / 'source'
    output.mkdir(parents=True, exist_ok=True)
    base = [str(args.sevenzip), 'x', '-y', '-bso0', '-bsp0', '-sccUTF-8', str(args.archive), '-o' + str(output)]
    subprocess.run(base + ['-ir!catalog.json', '-ir!global-metadata.dat', '-ir!sharedassets0.assets', '-ir!globalgamemanagers.assets'], check=True)
    catalogs = list(output.rglob('catalog.json'))
    if len(catalogs) != 1:
        raise ValueError('Expected exactly one Addressables catalog')
    root = catalogs[0].parents[3]
    catalog = Catalog(root)
    paths = {p for p in catalog.ids if (m := SCRIPT.fullmatch(p)) and m[2] == 'ja'} | TABLES
    names = catalog.bundles(paths)
    includes = args.work / 'text_bundles.txt'
    includes.write_text('\n'.join(('*' + n for n in names)) + '\n', encoding='utf-8')
    subprocess.run(base + ['-ir@' + str(includes)], check=True)
    print(str(root))
if __name__ == '__main__':
    main()
