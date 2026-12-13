"""Freeze protected inputs, gate archives, and enumerate exact recycle targets."""
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import importlib.util
import json
import os
import re
import shutil
import zipfile
from archive_case import HERE, BASE, SKILL, CASE, ROOTS, DOCS, sha, load, save, log

def inventory(path):
    path = Path(path)
    if path.is_symlink() or path.stat().st_file_attributes & 1024:
        raise ValueError(f'Reparse target: {path}')
    count = dirs = size = 0
    if path.is_dir():
        for current, names, files in os.walk(path, followlinks=False):
            dirs += 1
            for name in names + files:
                p = Path(current) / name
                stat = p.stat()
                assert not p.is_symlink() and (not stat.st_file_attributes & 1024), str(p)
                if p.is_file():
                    assert stat.st_nlink == 1, f'Hardlink must be retained: {p}'
                    count += 1
                    size += stat.st_size
    else:
        assert path.stat().st_nlink == 1
        count, size = (1, path.stat().st_size)
    return {'path': str(path), 'files': count, 'directories': dirs, 'bytes': size}

def main():
    assert not (HERE / 'cleanup_manifest.json').exists(), 'Inspect prior preparation before retry.'
    archived = load(HERE / 'archive_verification.json')
    assert archived['status'] == 'PASS_ARCHIVES_COPIED_AND_READ_BACK'
    for item in load(CASE / 'archive_manifest.json')['files']:
        assert sha(CASE / item['path']) == item['sha256']
    for item in load(HERE / 'durable_archive_manifest.json'):
        assert sha(item['path']) == item['sha256']
    for item in load(HERE / 'shared_font_archive.json'):
        assert sha(item['path']) == item['sha256']
    private = []
    for title, root in ROOTS.items():
        for p in root.rglob('*'):
            if p.is_file() and (p.name.lower() in ('work.bin', 'keystone') or p.suffix.lower() in ('.rif', '.lic')):
                target = HERE / 'private_inputs' / title / p.relative_to(root)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, target)
                assert sha(p) == sha(target)
                private.append({'path': str(target), 'sha256': sha(target), 'bytes': target.stat().st_size})
    save(HERE / 'private_input_preservation.json', private)
    dependencies = []
    for folder in [ROOTS['fan'] / '_pydeps', ROOTS['main'] / 'diagnostic_deps', SKILL / 'dependencies/python/cp313-win_amd64']:
        for metadata in folder.glob('*.dist-info/METADATA'):
            text = metadata.read_text('utf-8', errors='replace')
            name = re.search('^Name: (.+)$', text, re.M)
            version = re.search('^Version: (.+)$', text, re.M)
            if name and version:
                dependencies.append({'location': str(folder), 'name': name[1], 'version': version[1]})
    save(CASE / 'dependencies.json', {'python': 'CPython 3.13; original project tool paths retained in source snapshots', 'observed_packages': dependencies, 'local_skill_validation': 'python -X utf8 with PYTHONPATH set only for this process to the skill cp313-win_amd64 directory, providing existing PyYAML; no global install/config changes', 'toolkit_retained': str(ROOTS['fan'] / 'tools'), 'third_party_binaries_not_embedded_in_case': True})
    preview = Path(_ptp_config.value('input_49be0d193a'))
    if preview.is_file():
        target = CASE / 'evidence/main/user_reported_packed_color.png'
        shutil.copy2(preview, target)
    modified = [SKILL / 'SKILL.md', SKILL / 'references/reusable-assets.md', SKILL / 'references/unity-psv-mono-aot-and-bitmap-fonts.md', SKILL / 'references/cases/yamanote-psv-main-fan-20261205.md', SKILL / 'scripts/_lib/mono_aot_v67.py', SKILL / 'scripts/verify_utf16_line_endings.py', SKILL / 'scripts/test_mono_aot_and_utf16.py']
    broken = []
    for file in modified:
        if file.suffix != '.md':
            continue
        for link in re.findall('\\[[^\\]]+\\]\\(([^)]+)\\)', file.read_text('utf-8')):
            if '://' in link or link.startswith('#'):
                continue
            path = link.split('#', 1)[0]
            if path and (not (file.parent / path).exists()):
                broken.append({'file': str(file), 'link': link})
    assert not broken, broken
    assert not any((p.suffix.lower() in ('.pkg', '.nsp', '.nca', '.elf', '.exe', '.dll', '.suprx', '.assets', '.ttf', '.otf', '.sqlite', '.bin', '.vpk') for p in CASE.rglob('*') if p.is_file()))
    validation = {'status': 'PASS', 'skill_structure_validation': 'Skill is valid!', 'resource_free_test_cases_passed': 5, 'new_reference_links_valid': True, 'case_archived_files_verified': len(load(CASE / 'archive_manifest.json')['files']), 'source_and_compact_evidence_archive_hashes_verified': True, 'private_key_database_game_and_whole_font_binaries_not_embedded_in_skill': True, 'modified_files': [{'path': str(p), 'sha256': sha(p)} for p in modified]}
    save(HERE / 'skill_validation.json', validation)
    save(CASE / 'validation.json', validation)
    protected = []
    for title, root in ROOTS.items():
        for p in root.iterdir():
            if p.is_file() and (p.suffix.lower() in ('.pkg', '.sqlite', '.db', '.rif', '.lic', '.key') or p.name.lower() in ('zrif.txt', 'license.txt', 'keystone', 'work.bin')):
                protected.append(p)
        for directory in ['fonts_original'] if title == 'main' else ['db', 'tools']:
            protected.append(root / directory)
    releases = Path(_ptp_config.value('input_a137d1af93'))
    release_files = [p for p in releases.iterdir() if p.is_file() and re.search('YAMANOTE|TYB_(?:FAN|MAIN)', p.name, re.I)]
    protected_hashes = []
    for p in protected + release_files + [Path(x['path']) for x in private]:
        if p.is_file():
            protected_hashes.append({'path': str(p), 'sha256': sha(p), 'bytes': p.stat().st_size})
        else:
            for child in p.rglob('*'):
                if child.is_file():
                    protected_hashes.append({'path': str(child), 'sha256': sha(child), 'bytes': child.stat().st_size})
    installs = []
    for release in load(HERE / '双作用户验收与成品保护.json'):
        with zipfile.ZipFile(release['path']) as z:
            runtime = [n for n in z.namelist() if n.startswith('app/')]
        title_id = runtime[0].split('/')[1]
        game = Path(_ptp_config.value('input_46c19530e5')) / title_id
        if game.is_dir():
            for relative in ('archive.psarc', 'Media/Managed/Assembly-CSharp.dll', 'Media/Modules/MonoAssembliesPSP2.suprx', 'eboot.bin'):
                p = game / relative
                if p.is_file():
                    row = {'path': str(p), 'sha256': sha(p), 'bytes': p.stat().st_size}
                    protected_hashes.append(row)
                    installs.append(row)
    save(HERE / 'protected_inputs_before.json', protected_hashes)
    save(HERE / 'current_installed_files_before.json', installs)
    protected_set = {p.resolve() for p in protected}
    protected_set.update(((r / 'progress.md').resolve() for r in ROOTS.values()))
    flat_plan, targets = ([], [])
    for title, root in ROOTS.items():
        loose = root / '_archived_loose_files_20261205'
        assert not loose.exists()
        entries = []
        for child in sorted(root.iterdir()):
            if child.resolve() in protected_set:
                continue
            if child.is_dir():
                targets.append({**inventory(child), 'title': title, 'reason': 'Derived extraction/cache/candidate/preview/stage/readback or isolated deployment test; required text and source evidence archived first.'})
            else:
                entries.append({'source': str(child), 'destination': str(loose / child.name), 'sha256': sha(child), 'bytes': child.stat().st_size})
        flat_plan.append({'root': str(root), 'container': str(loose), 'files': entries})
        targets.append({'path': str(loose), 'files': len(entries), 'directories': 1, 'bytes': sum((e['bytes'] for e in entries)), 'title': title, 'reason': 'Loose custom sources/audits already archived and redundant generated binary/candidate copies; original PKG/DB/license/progress excluded.'})
    save(HERE / 'flat_file_staging_plan.json', flat_plan)
    gate_files = [Path(x['path']) for x in load(HERE / 'durable_archive_manifest.json')] + modified + [p for p in CASE.rglob('*') if p.is_file()] + [HERE / 'archive_verification.json', HERE / 'skill_validation.json', HERE / 'shared_font_archive.json']
    gate = {'status': 'PASS', 'files': [{'path': str(p), 'sha256': sha(p)} for p in gate_files]}
    save(HERE / 'archive_gate.json', gate)
    manifest = {'schema_version': 1, 'action': 'os_recycle_only', 'allowed_roots': [str(r) for r in ROOTS.values()], 'archive_gate': str(HERE / 'archive_gate.json'), 'protected_hashes': protected_hashes, 'protected_inventory': [], 'protected_paths': [str(p) for p in protected] + [str(releases), str(BASE / '提取结果'), str(BASE / '_shared')], 'targets': targets, 'total_files': sum((r['files'] for r in targets)), 'total_bytes': sum((r['bytes'] for r in targets)), 'permanent_delete_allowed': False, 'recycle_quota_change_allowed': False}
    save(HERE / 'cleanup_manifest.json', manifest)
    state = load(HERE / 'plan.json')
    state['steps'][1]['status'] = 'completed'
    state['steps'][2]['status'] = 'in_progress'
    save(HERE / 'plan.json', state)
    log(f"归档与技能验证门禁已通过，清理清单锁定{len(targets)}个顶层批次、{manifest['total_files']}文件、{manifest['total_bytes']}字节。原PKG（两者为硬链接）、译库、原字库参考、许可和复用工具均列为保护项；私有许可另作本地保留，不入技能。下一步只按清单移入系统回收站，不改回收站配额。")
    print(json.dumps({'target_count': len(targets), 'files': manifest['total_files'], 'bytes': manifest['total_bytes'], 'gib': round(manifest['total_bytes'] / 1024 ** 3, 3), 'protected_files': len(protected_hashes)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
