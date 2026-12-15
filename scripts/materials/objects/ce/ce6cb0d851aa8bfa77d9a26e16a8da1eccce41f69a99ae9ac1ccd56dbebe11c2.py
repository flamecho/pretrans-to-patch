"""Validate the incremental skill edit and hash-bind retained inputs before recycling."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import ast
import difflib
import hashlib
import json
from pathlib import Path
import re
import runpy
import sys
from archive_closeout import CASE, CLOSE, REPORT, SKILL, WORK, SHARED, copy_exact, digest, load, progress, save, timestamp

def main():
    assert not (CLOSE / 'archive_gate.json').exists(), 'Preserve the existing gate'
    progress('核对技能增量、源码语法、归档清单及受保护资料，准备回收站执行门槛。', True)
    preview = REPORT / '字体预览_寒蝉全圆_v1_20261209_run5'
    for path in sorted(preview.iterdir()):
        if path.is_file():
            copy_exact(path, CASE / 'evidence/approved-previews' / path.name)
    for name in ('字体来源与授权.json', '字体批准记录.json', 'LICENSE-ChillRoundF.txt', 'LICENSE-LXGW975Yuan.txt', 'LICENSE-ResourceHanRounded.md', 'LICENSE-SourceHanSerif.txt'):
        copy_exact(WORK / 'release_v0_1_3' / name, CASE / 'evidence/font-provenance' / name)
    matches = []
    for source in sorted((WORK / 'font_search').rglob('*.ttf')):
        value = digest(source)
        retained = [p for p in SHARED.rglob(source.name) if digest(p) == value]
        assert retained, f'Source font needs archival: {source}'
        matches.append({'temporary_source': str(source), 'retained': str(retained[0]), 'size': source.stat().st_size, 'sha256': value})
    save(CLOSE / 'source_font_retention.json', matches)
    manifest = []
    for path in sorted(CASE.rglob('*')):
        if path.is_file() and path.name != 'snapshot_manifest.json':
            manifest.append({'path': path.relative_to(CASE).as_posix(), 'size': path.stat().st_size, 'sha256': digest(path)})
    save(CASE / 'snapshot_manifest.json', {'case': CASE.name, 'created_at': timestamp(), 'file_count': len(manifest), 'bytes': sum((r['size'] for r in manifest)), 'files': manifest})
    sys.path.insert(0, str(SKILL / 'dependencies/python/cp313-win_amd64'))
    creator = Path(_ptp_config.value('input_9a11cc1c67'))
    validator = runpy.run_path(str(creator))
    valid, message = validator['validate_skill'](SKILL)
    assert valid, message
    changed_docs = ('SKILL.md', 'references/fonts.md', 'references/layout.md', 'references/psp-native-indexed-font-validation.md', 'references/psp-native-capacity-and-profile-regressions.md')
    links = []
    for relative in (*changed_docs, 'project-cases/hyakki-psp-memory-layout-20261210/SOURCE-NOTES.md'):
        source = SKILL / relative
        for match in re.finditer('(?<!!)\\[[^\\]]+\\]\\(([^\\s)]+)\\)', source.read_text('utf-8')):
            target = match.group(1).split('#', 1)[0]
            if not target or re.match('[a-z]+:', target):
                continue
            path = (source.parent / target).resolve()
            assert path.exists(), (source, target)
            links.append({'source': relative, 'target': target})
    scripts = sorted((CASE / 'sources').glob('*.py'))
    for path in scripts:
        ast.parse(path.read_text('utf-8-sig'), filename=str(path))
    before = {r['path']: r for r in load(REPORT / 'skill_snapshot_before_archive_20261210.json')['files']}
    after = {}
    for path in SKILL.rglob('*'):
        if path.is_file():
            rel = path.relative_to(SKILL).as_posix()
            after[rel] = {'path': rel, 'size': path.stat().st_size, 'sha256': digest(path)}
    removed = sorted(before.keys() - after.keys())
    changed = sorted((r for r in before.keys() & after.keys() if before[r]['sha256'] != after[r]['sha256']))
    added = sorted(after.keys() - before.keys())
    assert not removed, removed
    assert set(changed).issubset(set(changed_docs)), changed
    prefix = 'project-cases/hyakki-psp-memory-layout-20261210/'
    assert all((r.startswith(prefix) or r == 'references/psp-native-capacity-and-profile-regressions.md' for r in added)), added
    save(CLOSE / 'skill_changes.json', {'changed': changed, 'added': added, 'removed': removed, 'new_case_file_count': len(manifest), 'existing_structure_preserved': True})
    validation = {'status': 'PASS', 'quick_validate': message, 'initial_default_interpreter_error': 'PyYAML missing; resolved via existing skill dependencies', 'links_checked': len(links), 'archived_python_sources_parsed': len(scripts), 'historical_builders_executed': False, 'scope': 'frontmatter, links, syntax, archive hashes and bounded incremental edits; no game runtime test'}
    save(CLOSE / 'skill_validation.json', validation)
    for row in load(CLOSE / 'archive_manifest.json')['copies']:
        archived = Path(row['archived'])
        assert digest(archived) == row['sha256'], archived
    for row in manifest:
        assert digest(CASE / row['path']) == row['sha256']
    for row in load(CLOSE / 'protected_files.json')['files']:
        path = Path(row['path'])
        assert path.stat().st_size == row['size'] and digest(path) == row['sha256'], path
    gate_paths = [CLOSE / 'archive_manifest.json', CLOSE / 'skill_validation.json', CLOSE / 'skill_changes.json', CLOSE / 'protected_files.json', CLOSE / 'source_font_retention.json', CASE / 'snapshot_manifest.json']
    gate_paths.extend((SKILL / relative for relative in changed_docs))
    gate_paths.extend((CASE / row['path'] for row in manifest))
    gate_paths.extend((Path(row['archived']) for row in load(CLOSE / 'archive_manifest.json')['copies']))
    records = [{'path': str(p), 'size': p.stat().st_size, 'sha256': digest(p)} for p in sorted(set(gate_paths))]
    save(CLOSE / 'archive_gate.json', {'status': 'PASS', 'created_at': timestamp(), 'files': records, 'protected_hashes_checked': True, 'runtime_tested': False})
    progress(f'技能与归档核验通过：{len(scripts)}份历史脚本语法、{len(links)}个引用、{len(manifest)}份案例材料哈希及全部受保护文件一致；技能原结构保留。', True)
    print(json.dumps(validation, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
