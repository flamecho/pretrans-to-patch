"""Create a LayeredFS overlay that restores IPAex Gothic in a Vinculum patch.

This writes only to a separate output directory. It never modifies an
installed game directory or the input patch archive.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import zipfile
from pathlib import PurePosixPath
import UnityPy
PREFAB_PREFIX = 'atmosphere/contents/0100AD300B786000/romfs/Data/StreamingAssets/prefab/'
FONT_FAMILY = 'IPAex Gothic'

def safe_member(name: str) -> bool:
    path = PurePosixPath(name)
    return not path.is_absolute() and '\\' not in name and all((part not in {'', '.', '..'} for part in path.parts))

def restore_bundle(data: bytes, original_font: bytes) -> tuple[bytes, int]:
    env = UnityPy.load(data)
    count = 0
    for obj in env.objects:
        if obj.type.name != 'Font':
            continue
        tree = obj.read_typetree()
        tree['m_FontData'] = list(original_font)
        tree['m_FontNames'] = [FONT_FAMILY]
        obj.save_typetree(tree)
        count += 1
    if not count:
        return (data, 0)
    if len(env.files) != 1:
        raise ValueError(f'expected one Unity bundle container, found {len(env.files)}')
    restored = next(iter(env.files.values())).save(packer='original')
    check_env = UnityPy.load(restored)
    checked = 0
    for obj in check_env.objects:
        if obj.type.name != 'Font':
            continue
        tree = obj.read_typetree()
        if bytes(tree['m_FontData']) != original_font:
            raise ValueError(f'font readback mismatch in object {obj.path_id}')
        if tree.get('m_FontNames') != [FONT_FAMILY]:
            raise ValueError(f'font family readback mismatch in object {obj.path_id}')
        checked += 1
    if checked != count:
        raise ValueError('font object count changed during serialization')
    return (restored, count)

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('patch_zip', help='the Vinculum Hearts LayeredFS patch ZIP')
    parser.add_argument('original_font', help='official IPAex Gothic TTF file')
    parser.add_argument('output_directory', help='separate folder for generated overlay')
    args = parser.parse_args()
    font_path = args.original_font
    with open(font_path, 'rb') as stream:
        original_font = stream.read()
    if not original_font:
        raise SystemExit('The original font file is empty.')
    output_root = __import__('pathlib').Path(args.output_directory).resolve()
    output_root.mkdir(parents=True, exist_ok=True)
    changed_bundles = []
    font_count = 0
    with zipfile.ZipFile(args.patch_zip, 'r') as archive:
        for info in archive.infolist():
            name = info.filename
            if info.is_dir() or not name.startswith(PREFAB_PREFIX) or (not name.endswith('.jp')):
                continue
            if not safe_member(name):
                raise ValueError(f'unsafe archive member: {name}')
            patched, count = restore_bundle(archive.read(name), original_font)
            if not count:
                continue
            destination = (output_root / name).resolve()
            if output_root not in destination.parents:
                raise ValueError(f'output escaped requested folder: {name}')
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(patched)
            changed_bundles.append(name)
            font_count += count
    if not changed_bundles:
        raise SystemExit('No Unity font assets were found in the patch archive.')
    print(json.dumps({'output_directory': str(output_root), 'bundles': changed_bundles, 'bundle_count': len(changed_bundles), 'font_objects': font_count, 'original_font_bytes': len(original_font), 'original_font_sha256': hashlib.sha256(original_font).hexdigest(), 'runtime_tested': False}, ensure_ascii=False, indent=2))
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
