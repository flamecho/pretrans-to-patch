# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Romance MD (Switch): merge the base and 1.0.2 update and export text dependencies."""
import argparse, subprocess
from pathlib import Path
from _lib.stc_romfs import unpack

def packages(source, work, sevenzip):
    if not source.is_dir():
        raise ValueError('Expected the game source directory')
    found = {}
    for group in ('base', 'update'):
        suffix = '[Base].nsp' if group == 'base' else '[Up v1.0.2].nsp'
        direct = [p for p in source.glob('*.nsp') if p.name.endswith(suffix)]
        if len(direct) == 1:
            found[group] = direct[0]
            continue
        archives = [p for p in source.glob('*.rar') if ('[BASE]' in p.name if group == 'base' else 'Update102' in p.name)]
        if len(archives) != 1:
            raise ValueError('Expected exactly one ' + group + ' source archive')
        directory = work / group
        directory.mkdir(parents=True, exist_ok=True)
        result = subprocess.run([str(sevenzip), 'x', str(archives[0]), '-o' + str(directory), '-y', '-bsp0', '*.nsp'], capture_output=True, encoding='utf-8', errors='replace')
        if result.returncode:
            raise RuntimeError('7-Zip extraction failed: ' + result.stdout + result.stderr)
        files = list(directory.glob('*.nsp'))
        if len(files) != 1:
            raise ValueError('Expected one extracted ' + group + ' NSP')
        found[group] = files[0]
    return found

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Directory containing this title’s base/update RAR or NSP files')
    parser.add_argument('work', type=Path)
    parser.add_argument('--keyset', type=Path, required=True)
    parser.add_argument('--sevenzip', type=Path, default=Path(__import__('os').environ.get('PRETRANS_PATH_BA9C36FC3B9E', '7z')))
    args = parser.parse_args()
    sources = packages(args.source, args.work, args.sevenzip)
    unpack(sources['base'], sources['update'], args.work, args.keyset)
if __name__ == '__main__':
    main()
