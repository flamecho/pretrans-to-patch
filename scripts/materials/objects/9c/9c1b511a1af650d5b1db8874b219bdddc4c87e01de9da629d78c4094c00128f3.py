"""Validate added helper/docs, archived source identities and retention gates."""
import json
from pathlib import Path
import re
import subprocess
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from archive_case import CASE, HERE, SKILL, dump, sha, read, copy_verified, progress

def main():
    gate = read(HERE / 'archive-gate.json')
    assert gate['status'] == 'PASS'
    for row in gate['files']:
        assert sha(Path(row['path'])) == row['sha256'], row['path']
    helper_test = subprocess.run([sys.executable, '-X', 'utf8', str(SKILL / 'scripts/test_json_text_intake.py'), '-v'], capture_output=True, text=True, encoding='utf-8')
    (HERE / 'json-intake-unit-tests.log').write_text(helper_test.stdout + helper_test.stderr, encoding='utf-8')
    assert helper_test.returncode == 0, helper_test.stderr
    validator = SKILL.parent / '.system/skill-creator/scripts/quick_validate.py'
    skill_result = subprocess.run([sys.executable, '-X', 'utf8', str(validator), str(SKILL)], capture_output=True, text=True, encoding='utf-8')
    assert skill_result.returncode == 0, skill_result.stdout + skill_result.stderr
    real = read(HERE / 'json-intake-real-assets-validation.json')
    assert real['relaxed'] == 53 and real['strict'] == 81
    assert real['all_accepted_values_match_original_permissive_reader']
    compile_count = 0
    for path in [*CASE.rglob('*.py'), SKILL / 'scripts/_lib/json_text_intake.py', SKILL / 'scripts/test_json_text_intake.py']:
        compile(path.read_text(encoding='utf-8-sig'), str(path), 'exec')
        compile_count += 1
    updated = ['SKILL.md', 'references/reusable-assets.md', 'references/unity-switch-localization.md', 'references/unity-embedded-font-readback.md', 'references/soft-wrap-and-versioned-release.md', 'references/unity-late-text-and-release-freeze.md', 'references/cases/kamigami-unite-ns-20261206.md']
    link_count = 0
    for name in updated:
        path = SKILL / name
        for link in re.findall('\\]\\(([^)]+)\\)', path.read_text(encoding='utf-8')):
            target = link.split('#', 1)[0]
            if not target or '://' in target:
                continue
            assert (path.parent / target).exists(), (name, target)
            link_count += 1
    forbidden = {'.zip', '.nsp', '.xci', '.nca', '.nso', '.bin', '.elf', '.exe', '.dll', '.ttf', '.otf', '.sqlite', '.tik'}
    assert not [str(p) for p in CASE.rglob('*') if p.is_file() and p.suffix.lower() in forbidden]
    for name in ('json-intake-real-assets-validation.json', 'json-intake-unit-tests.log'):
        copy_verified(HERE / name, CASE / 'evidence' / name)
    result = {'status': 'PASS', 'skill_frontmatter': skill_result.stdout.strip(), 'generic_helper_tests': 8, 'strict_original_assets': real['strict'], 'relaxed_original_assets': real['relaxed'], 'compiled_source_files': compile_count, 'checked_relative_links': link_count, 'no_game_or_full_font_payload_in_skill_case': True, 'all_archived_source_hashes_match': True}
    dump(HERE / 'skill-archive-validation.json', result)
    copy_verified(HERE / 'skill-archive-validation.json', CASE / 'evidence/skill-archive-validation.json')
    for name in updated + ['scripts/_lib/json_text_intake.py', 'scripts/test_json_text_intake.py']:
        path = SKILL / name
        gate['files'].append({'path': str(path), 'bytes': path.stat().st_size, 'sha256': sha(path)})
    for path in (CASE / 'evidence/json-intake-real-assets-validation.json', CASE / 'evidence/json-intake-unit-tests.log', CASE / 'evidence/skill-archive-validation.json', HERE / 'skill-archive-validation.json'):
        gate['files'].append({'path': str(path), 'bytes': path.stat().st_size, 'sha256': sha(path)})
    gate['generic_helper_and_skill_checks'] = result
    dump(HERE / 'archive-gate.json', gate)
    progress(f'技能元数据、{link_count}处本地链接、{compile_count}份源码语法、8项通用测试及真实资源回读均通过；归档门禁已封存。')
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
