# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract metadata/scripts from the verified SGBDAT v1 resource envelope."""
from pathlib import Path, PurePosixPath
import argparse
from _lib.sgb import Archive

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pack', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--font', action='store_true')
    args = parser.parse_args()
    archive = Archive(args.pack)
    root = args.out.resolve()
    written = 0
    for entry in archive.zip.infolist():
        name = entry.filename
        if not (name.endswith('.sgr') or (args.font and name == 'font.ttf')):
            continue
        parts = PurePosixPath(name).parts
        if PurePosixPath(name).is_absolute() or '..' in parts or '\\' in name:
            raise ValueError(f'Unsafe member path: {name}')
        target = root.joinpath(*parts).resolve()
        if not target.is_relative_to(root):
            raise ValueError(f'Member escapes output: {name}')
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(archive.read(name))
        written += 1
    print(f'members={len(archive.zip.infolist())} extracted={written}')
if __name__ == '__main__':
    main()
