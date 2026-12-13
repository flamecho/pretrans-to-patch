from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import gc
import hashlib
from pathlib import Path
import UnityPy
OLD_TERM = '异端者—格里姆纳尔—'
NEW_TERM = '异端者-格里姆纳尔-'

def canonical_text(value: str) -> str:
    return value.replace(OLD_TERM, NEW_TERM)

def canonical_tree(value):
    if isinstance(value, str):
        return canonical_text(value)
    if isinstance(value, list):
        return [canonical_tree(item) for item in value]
    if isinstance(value, tuple):
        return tuple((canonical_tree(item) for item in value))
    if isinstance(value, dict):
        return {key: canonical_tree(item) for key, item in value.items()}
    return value

def string_changes(old, new, path=''):
    result = []
    if isinstance(old, str):
        if new != old:
            if new != canonical_text(old):
                raise ValueError(f'Unapproved wording change at {path}')
            result.append({'field': path, 'occurrences': old.count(OLD_TERM), 'before': old, 'after': new})
    elif isinstance(old, dict):
        if old.keys() != new.keys():
            raise ValueError(f'Object keys changed at {path}')
        for key in old:
            result.extend(string_changes(old[key], new[key], f'{path}.{key}'))
    elif isinstance(old, (list, tuple)):
        if len(old) != len(new):
            raise ValueError(f'Object list length changed at {path}')
        for index, (left, right) in enumerate(zip(old, new)):
            result.extend(string_changes(left, right, f'{path}[{index}]'))
    elif old != new:
        raise ValueError(f'Non-string field changed at {path}')
    return result

def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()

def replace_metadata(raw: bytes):
    from build_nameplate_romfs_only_2026_12_03 import replace_existing_literal_ids
    import redirect_static_native_literals as native
    literals = native.literals(raw)
    replacements = {index: canonical_text(value) for index, value in enumerate(literals) if OLD_TERM in value}
    rebuilt, checks = replace_existing_literal_ids(raw, replacements)
    return (rebuilt, {**checks, 'changed_literals': len(replacements), 'replaced_occurrences': sum((literals[index].count(OLD_TERM) for index in replacements)), 'literal_ids': sorted(replacements), 'source_sha256': digest(raw), 'target_sha256': digest(rebuilt)})

def apply_term_change(payload: Path) -> dict:
    asset_files = []
    for path in sorted((payload / 'romfs').rglob('*')):
        if not path.is_file() or path.suffix.lower() in {'.dat', '.bin', '.hash'}:
            continue
        raw = path.read_bytes()
        if path.suffix.lower() != '.bundle' and OLD_TERM.encode('utf-8') not in raw:
            continue
        env = UnityPy.load(raw)
        originals = {(obj.path_id, obj.type.name): obj.get_raw_data() for obj in env.objects}
        expected_trees = {}
        changes = []
        for obj in env.objects:
            if OLD_TERM.encode('utf-8') not in obj.get_raw_data():
                continue
            old_tree = obj.read_typetree()
            new_tree = canonical_tree(old_tree)
            fields = string_changes(old_tree, new_tree)
            if not fields:
                raise ValueError(f'Term bytes found outside readable string fields in {path.name}')
            obj.save_typetree(new_tree)
            expected_trees[obj.path_id, obj.type.name] = new_tree
            changes.append({'path_id': obj.path_id, 'type': obj.type.name, 'fields': fields, 'occurrences': sum((item['occurrences'] for item in fields))})
        if not changes:
            del env
            gc.collect()
            continue
        bundle = next(iter(env.files.values()))
        if path.suffix.lower() == '.bundle':
            rebuilt = bundle.save(packer='original')
        else:
            rebuilt = bundle.save()
        checked = UnityPy.load(rebuilt)
        checked_objects = {(obj.path_id, obj.type.name): obj for obj in checked.objects}
        if checked_objects.keys() != originals.keys():
            raise ValueError(f'Term replacement changed object identities in {path.name}')
        for key, obj in checked_objects.items():
            if key in expected_trees:
                if obj.read_typetree() != expected_trees[key]:
                    raise ValueError(f'Term replacement failed field readback in {path.name}')
            elif obj.get_raw_data() != originals[key]:
                raise ValueError(f'Term replacement changed another object in {path.name}')
        path.write_bytes(rebuilt)
        asset_files.append({'path': path.relative_to(payload).as_posix(), 'source_sha256': digest(raw), 'target_sha256': digest(rebuilt), 'objects': changes, 'occurrences': sum((row['occurrences'] for row in changes)), 'only_exact_term_replacement': True})
        del env, checked
        gc.collect()
    metadata_path = payload / 'romfs/Data/Managed/Metadata/global-metadata.dat'
    rebuilt_metadata, metadata_audit = replace_metadata(metadata_path.read_bytes())
    metadata_path.write_bytes(rebuilt_metadata)
    return {'user_approved_replacement': {'before': OLD_TERM, 'after': NEW_TERM}, 'asset_files': asset_files, 'asset_occurrences': sum((row['occurrences'] for row in asset_files)), 'metadata': metadata_audit, 'ips_unchanged': True}

def verify_packaged_term_change(archive, baseline: Path, audit: dict, story_paths: set[str]):
    checks = 0
    for row in audit['asset_files']:
        path = row['path']
        original = UnityPy.load((baseline / path).read_bytes())
        packaged = UnityPy.load(archive.read(path))
        left = {(obj.path_id, obj.type.name): obj for obj in original.objects}
        right = {(obj.path_id, obj.type.name): obj for obj in packaged.objects}
        if left.keys() != right.keys():
            raise ValueError(f'Packaged term object identities changed: {path}')
        changed_keys = {(obj['path_id'], obj['type']) for obj in row['objects']}
        for key, obj in right.items():
            if path in story_paths and obj.type.name == 'MonoBehaviour':
                continue
            if key in changed_keys:
                if obj.read_typetree() != canonical_tree(left[key].read_typetree()):
                    raise ValueError(f'Unexpected packaged term field changes: {path}')
            elif obj.get_raw_data() != left[key].get_raw_data():
                raise ValueError(f'Unexpected packaged term object change: {path}')
        checks += 1
    metadata_path = 'romfs/Data/Managed/Metadata/global-metadata.dat'
    expected, metadata_checks = replace_metadata((baseline / metadata_path).read_bytes())
    if archive.read(metadata_path) != expected:
        raise ValueError('Packaged metadata does not match the exact approved term replacement')
    if metadata_checks != audit['metadata']:
        raise ValueError('Packaged metadata audit does not match rebuilt literal IDs')
    return {'status': 'PASS', 'asset_files_reparsed': checks, 'metadata_literal_ids_preserved': True, 'only_approved_term_wording_changed': True}
