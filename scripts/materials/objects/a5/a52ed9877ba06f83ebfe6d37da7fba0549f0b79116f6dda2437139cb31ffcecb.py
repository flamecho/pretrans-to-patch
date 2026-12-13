# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Astoria Fate's Kiss RAR/ISO/TENOKE -> selected narrative resources."""
import argparse, json, subprocess
from pathlib import Path
from _lib.astoria_tenoke import export

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source', type=Path, help='RAR, ISO, or folder containing SETUP.exe and SETUP.bin')
    ap.add_argument('output', type=Path)
    ap.add_argument('--sevenzip', type=Path, default=Path(__import__('os').environ.get('PRETRANS_PATH_BA9C36FC3B9E', '7z')))
    a = ap.parse_args()
    source = a.source.resolve()
    a.output.mkdir(parents=True, exist_ok=True)
    staging = a.output / '_container'
    if source.is_file() and source.suffix.lower() == '.rar':
        staging.mkdir(parents=True, exist_ok=True)
        subprocess.run([str(a.sevenzip), 'x', str(source), '-o' + str(staging), '-y', '-bd', '-bso0'], check=True)
        images = list(staging.glob('*.iso'))
        if len(images) != 1:
            raise ValueError('Expected one ISO in source archive')
        source = images[0]
    if source.is_file() and source.suffix.lower() == '.iso':
        installer = staging / 'installer'
        installer.mkdir(parents=True, exist_ok=True)
        subprocess.run([str(a.sevenzip), 'e', str(source), 'SETUP.exe', 'SETUP.bin', '-o' + str(installer), '-y', '-bd', '-bso0'], check=True)
    elif source.is_dir():
        installer = source
    else:
        raise ValueError('Unsupported source')
    m = export(installer, a.output)
    print(json.dumps({k: m[k] for k in ('installer_entries', 'bundles', 'scripts')}))
if __name__ == '__main__':
    main()
