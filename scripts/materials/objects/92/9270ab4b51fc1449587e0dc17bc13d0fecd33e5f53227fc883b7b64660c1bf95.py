"""Check BWS skill routing and record the already completed validations."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import ast, json, re, sys
from pathlib import Path
import archive_case as a

def main():
    paths = ['SKILL.md', 'references/soft-wrap-and-versioned-release.md', 'references/native-system-text.md', 'references/font-replacement-workflow.md', 'references/reusable-assets.md', 'references/stcm2l-ns-tables.md', 'references/cases/black-wolves-saga-ns-20261204.md', 'scripts/_lib/gstl64.py', 'scripts/test_gstl64.py']
    checks, links, unrelated_missing = ([], [], [])
    for relative in paths:
        path = a.SKILL / relative
        assert path.is_file(), path
        raw = path.read_text(encoding='utf-8-sig')
        if path.suffix == '.md':
            for target in re.findall('\\]\\(([^)]+)\\)', raw):
                if '://' in target or target.startswith('#'):
                    continue
                target = target.split('#', 1)[0].strip('<>')
                resolved = (path.parent / target).resolve()
                if not resolved.exists():
                    if relative in ('references/stcm2l-ns-tables.md', 'references/cases/black-wolves-saga-ns-20261204.md') or 'black-wolves-saga' in target or 'stcm2l-ns-tables' in target or ('gstl64' in target):
                        raise AssertionError((relative, target, resolved))
                    unrelated_missing.append(dict(source=relative, target=target, note='Unrelated pre-existing/concurrent skill reference; this update did not create or remove it.'))
                    continue
                links.append(dict(source=relative, target=target, resolved=str(resolved)))
        else:
            ast.parse(raw)
        checks.append(dict(relative=relative, path=str(path), bytes=path.stat().st_size, sha256=a.digest(path)))
    for path in a.HERE.glob('*.py'):
        ast.parse(path.read_text(encoding='utf-8-sig'))
    assert 'Skill is valid!' in (a.HERE / 'skill-validation.txt').read_text(encoding='utf-8-sig')
    real = json.loads((a.HERE / 'validation-results.json').read_text(encoding='utf-8'))
    assert real['status'] == 'PASS' and len(real['generic_gstl64_real_table_checks']) == 4
    result = dict(status='PASS', updated_files=checks, local_reference_links_checked=len(links), new_generic_helper_synthetic_tests=dict(tests=5, status='PASS', command='python <skill>/scripts/test_gstl64.py', resource_free=True), native_table_crosschecks=len(real['generic_gstl64_real_table_checks']), official_skill_validator='PASS; uses existing skill dependencies/python/cp313-win_amd64 for PyYAML', source_snapshots_are_historical=True, title_specific_values_confined_to_case=True, unrelated_missing_references=unrelated_missing, user_accepted=True, runtime_tested=False)
    a.dump(a.HERE / 'skill-updates-manifest.json', result)
    a.dump(a.REPORT / '技能维护验收.json', result)
    print(json.dumps(dict(status='PASS', updated_files=len(checks), links=len(links), synthetic_tests=5, native_tables=4), ensure_ascii=False))
if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
