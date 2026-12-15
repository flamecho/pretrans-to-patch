"""Validate new skill resources and freeze the compact case archive manifest."""
from __future__ import annotations
import _ptp_source_config_af7950bb33 as _ptp_config
import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
SKILL = Path(_ptp_config.value('input_36ecb1fbf5'))
CASE = SKILL / 'project-cases/vinculum-ns-20261204'
WORK = Path(_ptp_config.value('input_1816792899'))
DURABLE = Path(_ptp_config.value('input_291e149592'))

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def main():
    docs = [SKILL / name for name in ('SKILL.md', 'references/unity-embedded-font-readback.md', 'references/cases/vinculum-ns-font-wrap-20261204.md', 'references/soft-wrap-and-versioned-release.md', 'references/unity-switch-localization.md', 'references/reusable-assets.md')]
    missing = []
    checked_links = 0
    for path in docs:
        text = path.read_text(encoding='utf-8')
        for target in re.findall('\\]\\(([^)]+)\\)', text):
            if '://' in target or target.startswith('#'):
                continue
            part = target.split('#', 1)[0]
            if part and (not (path.parent / part).resolve().exists()):
                missing.append((str(path), target))
            checked_links += 1
    if missing:
        raise AssertionError(missing)
    scripts = list((CASE / 'source').rglob('*.py')) + [SKILL / 'scripts/verify_unity_embedded_fonts.py', SKILL / 'scripts/test_verify_unity_embedded_fonts.py', CASE / 'closeout/recycle_audit.py']
    for path in scripts:
        ast.parse(path.read_text(encoding='utf-8-sig'), filename=str(path))
    env = dict(os.environ)
    env['PYTHONUTF8'] = '1'
    env['PYTHONPATH'] = str(WORK / 'skill_validation_dependencies')
    validator = subprocess.run([sys.executable, str(Path(_ptp_config.value('input_a1f60f03f4'))), str(SKILL)], text=True, capture_output=True, encoding='utf-8', env=env)
    if validator.returncode:
        raise RuntimeError(validator.stdout + validator.stderr)
    unit = subprocess.run([sys.executable, str(SKILL / 'scripts/test_verify_unity_embedded_fonts.py')], text=True, capture_output=True, encoding='utf-8', env=env)
    if unit.returncode:
        raise RuntimeError(unit.stdout + unit.stderr)
    actual = json.loads((CASE / 'evidence/generic-embedded-font-verification.json').read_text(encoding='utf-8'))
    if (actual['status'], actual['bundles_checked'], actual['font_objects_checked']) != ('PASS', 10, 40):
        raise AssertionError('New generic verifier did not pass actual accepted release')
    for src in (DURABLE / '收尾记录/archive_vinculum.py', Path(__file__)):
        shutil.copyfile(src, CASE / 'closeout' / src.name)
    report = {'status': 'PASS', 'skill_format': validator.stdout.strip(), 'generic_verifier_tests': unit.stdout + unit.stderr, 'generic_verifier_actual_release': {key: actual[key] for key in ('status', 'bundles_checked', 'font_objects_checked')}, 'python_sources_parsed': len(scripts), 'markdown_links_checked': checked_links, 'modified_or_new_skill_resources': [{'path': str(path), 'size': path.stat().st_size, 'sha256': sha(path)} for path in docs + [SKILL / 'scripts/verify_unity_embedded_fonts.py', SKILL / 'scripts/test_verify_unity_embedded_fonts.py']], 'validation_dependency': 'PyYAML 6.0.3 temporarily installed in task workspace after default index timeout; no shared Python installation changed', 'runtime_tested': False}
    save(CASE / 'evidence/skill-validation.json', report)
    save(DURABLE / '收尾记录/技能归档核验.json', report)
    manifest_path = CASE / 'archive-manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    existing = {row['relative_path'] for row in manifest['entries']}
    additions = ['evidence/embedded-font-manifest.json', 'evidence/generic-embedded-font-verification.json', 'evidence/skill-validation.json', 'closeout/archive_vinculum.py', 'closeout/validate_archive.py', 'closeout/recycle_audit.py', 'closeout/recycle_workspace.ps1']
    for relative in additions:
        path = CASE / relative
        if relative not in existing:
            manifest['entries'].append({'path': str(path), 'relative_path': relative, 'role': 'actual_generic_verification_or_title_specific_closeout_source', 'size': path.stat().st_size, 'sha256': sha(path)})
    for row in manifest['entries']:
        if Path(row['path']).stat().st_size != row['size'] or sha(row['path']) != row['sha256']:
            raise AssertionError(f"Archived file drifted: {row['path']}")
    manifest['files'] = len(manifest['entries'])
    manifest['bytes'] = sum((row['size'] for row in manifest['entries']))
    manifest['skill_validation'] = 'PASS'
    save(manifest_path, manifest)
    print(json.dumps({'status': 'PASS', 'archive_files': manifest['files'], 'archive_bytes': manifest['bytes'], 'python_sources_parsed': len(scripts), 'links_checked': checked_links}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
