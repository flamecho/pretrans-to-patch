"""Restore a deduplicated reference archive into a NEW directory only."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
import hashlib
import json
import zipfile
from pathlib import Path
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('archive', type=Path)
parser.add_argument('new_directory', type=Path)
args = parser.parse_args()
dest = args.new_directory.resolve()
if dest.exists():
    raise SystemExit('Destination must not exist; existing files are never overwritten.')
with zipfile.ZipFile(args.archive) as z:
    manifest = json.loads(z.read('manifest.json'))
    for row in manifest['files']:
        rel = Path(row['path'])
        if rel.is_absolute() or '..' in rel.parts or (not (dest / rel).resolve().is_relative_to(dest)):
            raise SystemExit('Unsafe relative member')
        blob = z.read('blobs/' + row['sha256'])
        if len(blob) != row['bytes'] or hashlib.sha256(blob).hexdigest() != row['sha256']:
            raise SystemExit('Damaged archive member')
    for row in manifest['files']:
        out = dest / row['path']
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open('xb') as f:
            f.write(z.read('blobs/' + row['sha256']))
print('Restored', len(manifest['files']), 'files into', dest)
