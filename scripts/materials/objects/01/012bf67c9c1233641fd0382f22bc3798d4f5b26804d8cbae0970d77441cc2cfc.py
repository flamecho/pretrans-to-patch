"""List or extract regular files from an Electron ASAR without launching the app."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import struct

def load_header(archive: Path):
    size = archive.stat().st_size
    with archive.open('rb') as stream:
        prefix = stream.read(16)
        if len(prefix) != 16:
            raise ValueError('ASAR is shorter than its header')
        if struct.unpack_from('<I', prefix, 0)[0] != 4:
            raise ValueError('unexpected ASAR pickle prefix')
        pickle_size, json_size, string_size = struct.unpack_from('<III', prefix, 4)
        if json_size + 4 != pickle_size or string_size + 4 != json_size:
            raise ValueError('inconsistent ASAR header lengths')
        if 16 + string_size > size:
            raise ValueError('ASAR header exceeds archive size')
        stream.seek(16)
        raw = stream.read(string_size)
        root = json.loads(raw.decode('utf-8'))
    data_base = 8 + pickle_size
    if data_base > size:
        raise ValueError('ASAR data base exceeds archive size')
    return (root, data_base)

def file_entries(root: dict):
    result = {}

    def visit(node: dict, prefix: str=''):
        for name, entry in node.get('files', {}).items():
            path = f'{prefix}/{name}' if prefix else name
            if 'files' in entry:
                visit(entry, path)
            else:
                result[path] = entry
    visit(root)
    return result

def member_bytes(archive: Path, data_base: int, name: str, entry: dict) -> bytes:
    if 'offset' not in entry or 'size' not in entry or entry.get('unpacked'):
        raise ValueError(f'member is not a regular packed file: {name}')
    offset, length = (int(entry['offset']), int(entry['size']))
    if offset < 0 or length < 0 or data_base + offset + length > archive.stat().st_size:
        raise ValueError(f'member extent exceeds ASAR: {name}')
    with archive.open('rb') as stream:
        stream.seek(data_base + offset)
        payload = stream.read(length)
    if len(payload) != length:
        raise ValueError(f'short read: {name}')
    integrity = entry.get('integrity')
    if integrity and integrity.get('algorithm') == 'SHA256':
        digest = hashlib.sha256(payload).digest()
        import base64
        if base64.b64encode(digest).decode('ascii') != integrity.get('hash'):
            raise ValueError(f'ASAR SHA-256 mismatch: {name}')
    return payload

def safe_target(root: Path, name: str) -> Path:
    logical = PurePosixPath(name)
    if logical.is_absolute() or any((part in {'', '.', '..'} for part in logical.parts)):
        raise ValueError(f'unsafe member path: {name}')
    target = root.joinpath(*logical.parts)
    root_abs = root.resolve()
    target_abs = target.resolve()
    if os.path.commonpath([str(root_abs), str(target_abs)]) != str(root_abs):
        raise ValueError(f'member escapes output root: {name}')
    return target

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('archive', type=Path)
    parser.add_argument('--prefix', action='append', default=[], help='member path prefix; repeatable')
    parser.add_argument('--suffix', action='append', default=[], help='member suffix; repeatable')
    parser.add_argument('--extract', type=Path, help='extract matches under this directory')
    parser.add_argument('--manifest', type=Path, help='write a JSON manifest')
    args = parser.parse_args()
    root, data_base = load_header(args.archive)
    entries = file_entries(root)
    selected = []
    for name, entry in sorted(entries.items()):
        if args.prefix and (not any((name.startswith(prefix) for prefix in args.prefix))):
            continue
        if args.suffix and (not any((name.endswith(suffix) for suffix in args.suffix))):
            continue
        selected.append((name, entry))
    manifest = []
    for name, entry in selected:
        row = {'member': name, 'size': entry.get('size'), 'offset': entry.get('offset'), 'unpacked': bool(entry.get('unpacked')), 'integrity': entry.get('integrity')}
        if args.extract:
            data = member_bytes(args.archive, data_base, name, entry)
            target = safe_target(args.extract, name)
            if target.exists():
                raise FileExistsError(target)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            row['sha256'] = hashlib.sha256(data).hexdigest()
            row['output'] = str(target)
        manifest.append(row)
    if args.manifest:
        args.manifest.parent.mkdir(parents=True, exist_ok=True)
        args.manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'archive': str(args.archive), 'archive_bytes': args.archive.stat().st_size, 'data_base': data_base, 'members_total': len(entries), 'members_selected': len(selected), 'bytes_selected': sum((int(e.get('size', 0)) for _, e in selected))}, ensure_ascii=False))
    for row in manifest:
        print(f"{row['size']}\t{row['member']}")
if __name__ == '__main__':
    main()
