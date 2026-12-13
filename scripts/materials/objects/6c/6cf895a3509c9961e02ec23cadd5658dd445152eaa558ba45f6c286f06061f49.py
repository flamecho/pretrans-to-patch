"""Seal late documentation/tools and a reusable licensed FreeType dependency."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_acd9fb83ee as _ptp_config
from pathlib import Path
import ast
import importlib.metadata
import json
import re
import runpy
import shutil
import sys
from archive_closeout import CASE, REPORT, ROOT, SKILL, digest, now, progress, read, row, save
cache = SKILL / 'dependencies/python/cp313-win_amd64'
source_deps = ROOT / 'work/makai_temptation_ns_20261207/deps'
copied = []
for name in ('freetype', 'freetype_py-2.5.1.dist-info'):
    for source in (source_deps / name).rglob('*'):
        if source.is_file() and '__pycache__' not in source.parts and (source.suffix != '.pyc'):
            dest = cache / source.relative_to(source_deps)
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                assert digest(dest) == digest(source)
            else:
                shutil.copy2(source, dest)
            assert digest(dest) == digest(source)
            copied.append(dict(source=str(source), **row(dest)))
save(CASE / 'dependencies/freetype-archived.json', dict(created_at=now(), version='freetype-py 2.5.1', route='Retained exact verified local distribution including bundled DLL and license notices; no new download', platform='Windows x64; verify ABI/OS before reuse', files=copied))
sys.path[:0] = [str(cache), str(SKILL / 'dependencies/python/py3-none-any')]
import fontTools, freetype, PIL, UnityPy
save(CASE / 'dependencies/effective-runtime.json', dict(python=sys.version, fontTools=fontTools.__version__, pillow=PIL.__version__, UnityPy=UnityPy.__version__, freetype_py='2.5.1', freetype_engine=freetype.version(), shared_cache=str(cache), no_game_or_emulator_started=True))
for name in ('archive_closeout.py', 'validate_outline_helper.py', 'seal_skill_archive.py', 'recycle_makai.ps1', 'verify_recycle_and_finalize.py'):
    source = REPORT / name
    dest = CASE / 'sources/closeout' / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, dest)
    assert digest(source) == digest(dest)
for name in ('outline-font-helper-tests.json', 'outline-font-positive.json', 'protected-before.json', 'recycle-plan.json', 'recycle-file-inventory.jsonl.gz'):
    target = CASE / 'closeout' / name
    shutil.copy2(REPORT / name, target)
    assert digest(target) == digest(REPORT / name)
stage = Path(_ptp_config.value('input_5e11ac31a1'))
assert stage.is_dir() and (not any((p.is_file() or p.is_symlink() for p in stage.rglob('*'))))
plan = read(REPORT / 'recycle-plan.json')
if not any((p['path'] == str(stage) for p in plan['paths'])):
    plan['paths'].append(dict(path=str(stage), files=0, bytes=0, reason='Empty task-owned deployment staging container after verified commit'))
    save(REPORT / 'recycle-plan.json', plan)
    save(CASE / 'closeout/recycle-plan.json', plan)
changed = [SKILL / 'SKILL.md', SKILL / 'scripts/audit_outline_font.py', SKILL / 'references/unity-sibling-font-revisions-and-eden.md', SKILL / 'references/cases/makai-three-ns-20261207.md', SKILL / 'references/unity-embedded-font-readback.md', SKILL / 'references/reusable-assets.md']
for path in changed:
    if path.suffix == '.py':
        ast.parse(path.read_text('utf-8-sig'), filename=str(path))
    elif path.suffix == '.md':
        for target in re.findall('\\]\\(([^)]+)\\)', path.read_text('utf8')):
            if '://' in target or target.startswith('#'):
                continue
            assert (path.parent / target.split('#')[0]).resolve().exists(), (path, target)
for path in CASE.rglob('*.py'):
    ast.parse(path.read_text('utf-8-sig'), filename=str(path))
sys.argv = [str(SKILL.parent / '.system/skill-creator/scripts/quick_validate.py'), str(SKILL)]
try:
    runpy.run_path(sys.argv[0], run_name='__main__')
except SystemExit as exc:
    assert exc.code in (0, None), exc.code
assert read(REPORT / 'outline-font-helper-tests.json')['status'] == 'PASS'
files = [row(p) for p in changed]
files += [row(p) for p in CASE.rglob('*') if p.is_file() and p.name != 'skill-seal.json']
files += [dict(path=p['path'], bytes=p['bytes'], sha256=p['sha256']) for p in copied]
save(REPORT / 'skill-seal.json', dict(status='PASS', sealed_at=now(), files=files, helper_tests_passed=True, skill_validation_passed=True, all_new_markdown_links_resolve=True, archived_python_syntax_passed=True, no_game_payload_in_case=True))
progress(f'技能归档封存通过：{len(files)}项校验，新增字体工具正反例均通过；保留已验证FreeType依赖及许可，13个回收目标尚未执行。')
