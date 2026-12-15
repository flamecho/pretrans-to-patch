"""Read-only artifact checks; refreshes only closeout verification records.

Does not rebuild patches, restore historical inputs, or perform recycling.
"""
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import ast
import hashlib
import importlib.util
import json
import os
import re
import stat
import struct
import subprocess
import sys
CLOSE = Path(__file__).resolve().parent
DURABLE = CLOSE.parent
SKILL = Path(_ptp_config.value('input_a62f8280e4'))
ARCHIVE = SKILL / 'project-cases/periodcube-font-revision-20261203'

def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result

def main():
    timestamp = datetime.now(timezone(timedelta(hours=8))).isoformat()
    manifest = load(ARCHIVE / 'archive-manifest.json')
    assert manifest == load(CLOSE / '技能归档清单.json')
    total = 0
    for entry in manifest['files']:
        path = (ARCHIVE / entry['path']).resolve()
        assert path.is_relative_to(ARCHIVE.resolve())
        assert path.is_file() and path.stat().st_size == entry['size'], path
        assert sha(path) == entry['sha256'], path
        if path.suffix == '.py':
            ast.parse(path.read_text(encoding='utf-8-sig'), filename=str(path))
        total += entry['size']
    assert len(manifest['files']) == 43 and total == 1475335
    validation = load(CLOSE / '技能归档验证.json')
    prior_files = validation['files']
    changed_hashes = []
    files = []
    for entry in prior_files:
        path = SKILL / entry['path']
        digest = sha(path)
        if digest != entry['sha256']:
            changed_hashes.append(entry['path'])
        files.append(dict(path=entry['path'], sha256=digest, bytes=path.stat().st_size))
        if path.suffix == '.py':
            ast.parse(path.read_text(encoding='utf-8-sig'), filename=str(path))
        elif path.suffix == '.md':
            for link in re.findall('\\]\\(([^)]+)\\)', path.read_text(encoding='utf-8')):
                if '://' in link or link.startswith('#'):
                    continue
                assert (path.parent / link.split('#', 1)[0]).resolve().exists(), (path, link)
    quick = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(SKILL.parent / '.system/skill-creator/scripts/quick_validate.py'), str(SKILL)], check=True, text=True, encoding='utf-8', capture_output=True)
    assert 'Skill is valid!' in quick.stdout
    validation.update(files=files, finalized_at=timestamp, final_reference_hashes_refreshed=sorted(set(validation.get('final_reference_hashes_refreshed', []) + changed_hashes)), refresh_note='Includes the final Recycle Bin quota/stale-receipt lessons.', quick_validation=quick.stdout.strip())
    release = load(DURABLE / 'release_v1_0_1.json')
    patch = Path(release['archive'])
    assert patch.is_file() and patch.stat().st_size == release['bytes']
    assert sha(patch) == release['sha256']
    verifier = module('closeout_verify_patch_zip', SKILL / 'scripts/verify_patch_zip.py')
    zip_check = verifier.verify(str(patch), 'manifest.json', [])
    assert zip_check['status'] == 'PASS'
    receipt = load(CLOSE / '回收回执.json')
    assert receipt['status'] == 'recycled_and_verified'
    assert not Path(receipt['target']).exists()
    recycled = receipt['recycle_receipt']
    metadata_path = Path(recycled['metadata'])
    payload = Path(recycled['payload'])
    if metadata_path.exists() and payload.exists():
        metadata = metadata_path.read_bytes()
        version, original_size, _ = struct.unpack_from('<QQQ', metadata)
        assert version in (1, 2)
        if version == 2:
            length = struct.unpack_from('<I', metadata, 24)[0]
            original_path = metadata[28:28 + length * 2].decode('utf-16le').rstrip('\x00')
        else:
            original_path = metadata[24:544].decode('utf-16le').rstrip('\x00')
        assert original_path == receipt['target']
        assert original_size == receipt['logical_bytes']
        assert payload.is_dir()
        assert not payload.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
        recovered = {}
        directory_count = 0
        for parent, directories, filenames in os.walk(payload, followlinks=False):
            for name in directories + filenames:
                path = Path(parent) / name
                assert not path.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT, path
            directory_count += len(directories)
            for name in filenames:
                path = Path(parent) / name
                recovered[path.relative_to(payload).as_posix()] = path.stat().st_size
        before = load(CLOSE / '清理前清单.json')
        expected = {entry['path']: entry['size'] for entry in before['files_inventory']}
        assert recovered == expected
        assert len(recovered) == receipt['files'] == 218
        assert directory_count == receipt['directories'] == 38
        assert sum(recovered.values()) == receipt['logical_bytes'] == 434393932
        bin_state = dict(current_payload_verified=True, original_path_metadata_verified=True, recycled_relative_paths_sizes_verified=True)
    else:
        assert not metadata_path.exists() and (not payload.exists())
        matches = []
        checked = 0
        for path in metadata_path.parent.glob('$I*'):
            if not path.is_file():
                continue
            raw = path.read_bytes()
            if len(raw) < 28:
                continue
            version = struct.unpack_from('<Q', raw)[0]
            if version == 2:
                length = struct.unpack_from('<I', raw, 24)[0]
                original = raw[28:28 + length * 2].decode('utf-16le').rstrip('\x00')
            elif version == 1:
                original = raw[24:544].decode('utf-16le').rstrip('\x00')
            else:
                continue
            checked += 1
            if original.casefold() == receipt['target'].casefold():
                matches.append(str(path))
        assert not matches, 'A different receipt now names this task; review it without mutating.'
        assert receipt['recycled_payload']['files'] == 218
        assert receipt['recycled_payload']['logical_bytes'] == 434393932
        assert receipt['existing_bin_validation']['exact_os_delta_verified']
        bin_state = dict(current_payload_verified=False, current_metadata_exists=False, current_payload_exists=False, exact_path_metadata_matches=matches, current_metadata_checked=checked, prior_successful_recycle_verified_at=receipt['completed_at'], prior_receipt_sha256=sha(CLOSE / '回收回执.json'), note='The successful 16:34 recycle receipt remains historical evidence. At final read-only recheck both its Windows metadata and payload were absent; no replacement receipt for the exact original path was found. Subsequent disposition/cause is unknown. This pass neither deleted nor restored/reconstructed any recycled content.')
    for font in receipt['shared_fonts']:
        path = Path(font['path'])
        assert path.stat().st_size == font['size'] and sha(path) == font['sha256'], path
    assert not Path(_ptp_config.value('input_bca1e259ba')).exists()
    for path in CLOSE.glob('*.py'):
        ast.parse(path.read_text(encoding='utf-8-sig'), filename=str(path))
    for path in (DURABLE / '归档清理完成.md', DURABLE / '完成记录.md'):
        for link in re.findall('\\]\\(([^)]+)\\)', path.read_text(encoding='utf-8')):
            if '://' in link or link.startswith('#'):
                continue
            assert (path.parent / link.split('#', 1)[0]).resolve().exists(), (path, link)
    report = dict(status='PASS' if bin_state['current_payload_verified'] else 'PASS_WITH_DISPOSITION_NOTE', checked_at=timestamp, archive_files=43, archive_bytes=total, archive_member_hashes_verified=True, changed_script_syntax_valid=True, updated_markdown_links_resolved=True, skill_quick_validation=quick.stdout.strip(), accepted_patch=str(patch), accepted_patch_bytes=patch.stat().st_size, accepted_patch_sha256=release['sha256'], accepted_patch_unchanged=True, zip_verification=zip_check, recycle_status_at_completed_operation=receipt['status'], recycled_files=receipt['files'], recycled_subdirectories=receipt['directories'], recycled_bytes=receipt['logical_bytes'], recycle_bin_current_state=bin_state, shared_fonts_unchanged=True, loose_closeout_helper_archived=True, agent_runtime_tested=False, user_accepted=True, actions='Read-only artifact checks; only verification records refreshed.')
    save(CLOSE / '技能归档验证.json', validation)
    save(CLOSE / '最终核验.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
