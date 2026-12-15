"""Read-only skill/archive checks and durable closeout validation report."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_d4671e3790 as _ptp_config
import ast
import contextlib
import io
import json
from pathlib import Path
import re
import runpy
import sys
import zipfile
from closeout import ARCHIVE, CLOSE, SKILL, WORK, now, progress, save, sha
case = SKILL / 'project-cases/garnet-cradle-psp-20261207'
sys.path.insert(0, str(SKILL / 'dependencies/python/cp313-win_amd64'))
validator = runpy.run_path(_ptp_config.value('input_1a9616564a'))
valid, message = validator['validate_skill'](SKILL)
assert valid, message
changes = json.loads((ARCHIVE / 'skill_changes.json').read_text('utf-8'))
docs = [Path(row['path']) for row in changes['modified']]
docs += [SKILL / p for p in changes['added_references']]
docs += [case / 'SOURCE-NOTES.md']
links = []
for doc in docs:
    text = doc.read_text('utf-8-sig')
    for target in re.findall('\\[[^\\]]*\\]\\(([^)]+)\\)', text):
        if '://' in target or target.startswith('#'):
            continue
        target = target.split('#', 1)[0]
        resolved = (doc.parent / target).resolve()
        assert resolved.exists(), (str(doc), target)
        links.append(dict(document=str(doc.relative_to(SKILL)), link=target))
    assert '\x00' not in text
snapshot = json.loads((case / 'snapshot_manifest.json').read_text('utf-8'))
python_files = 0
for row in snapshot['files']:
    p = case / row['archived']
    assert p.stat().st_size == row['bytes'] and sha(p) == row['sha256'], p
    assert sha(row['source']) == row['sha256'], row['source']
    assert p.suffix.lower() not in {'.iso', '.bin', '.elf', '.uf', '.cpk', '.dns', '.gz', '.otf', '.ttf', '.sqlite', '.exe', '.dll'}
    if p.suffix == '.py':
        ast.parse(p.read_text('utf-8-sig'), filename=str(p))
        python_files += 1
    elif p.suffix == '.json':
        json.loads(p.read_text('utf-8-sig'))
manifest = json.loads((ARCHIVE / 'archive_manifest.json').read_text('utf-8'))
assert sha(manifest['archive']) == manifest['archive_sha256']
required = {'revision_v1_2/PatchEngine.cs', 'revision_v1_2/PatcherReferenceGui.cs', 'revision_v1_2/build.ps1', 'revision_v1_2/members.gz', 'db/translation.sqlite', 'build/EBOOT.rebuilt.BIN', 'build/DATA0.disc.CPK', 'build/DATA0.rebuilt.DNS', 'build/final_script_readback.json', 'build/native_full_font_verification.json', 'translation/corpus_reviewed_v2.json', 'translation/layout_v1.json'}
names = {row['relative'] for row in manifest['entries']}
assert required <= names, required - names
with zipfile.ZipFile(manifest['archive']) as z:
    for name in required:
        assert z.getinfo(name).file_size > 0
    state = json.loads(z.read('project_state.json'))
    assert state['user_accepted'] is True and state['runtime_tested'] is False
for row in changes['modified']:
    row['after_sha256'] = sha(row['path'])
save(ARCHIVE / 'skill_changes.json', changes)
report = dict(checked_at=now(), skill_validator=message, dependency_note='First standalone attempt lacked yaml; validation then used the existing skill dependency directory. No packages installed.', modified_documents=len(docs), local_links_verified=len(links), links=links, exact_source_snapshots_verified=len(snapshot['files']), python_snapshots_syntax_checked=python_files, archive_sha256_verified=True, archive_required_inputs=sorted(required), archive_member_full_crc_size_sha256_readback='3751 members verified in archive phase; report and manifest retained', template_assets_modified=False, game_payloads_in_skill=False, user_accepted=True, runtime_tested=False, game_or_emulator_launched=False)
save(ARCHIVE / 'skill_and_archive_validation.json', report)
for name in ['retained_inputs_and_releases.json', 'skill_changes.json', 'skill_and_archive_validation.json']:
    dest = case / 'closeout' / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes((ARCHIVE / name).read_bytes())
progress(f"技能入口校验通过；{len(links)}个本地链接、{len(snapshot['files'])}份快照与原文件哈希、{python_files}份Python语法及长期归档必需输入核对通过。验收与未运行游戏的状态分开记录，开始回收站安全预检。")
print(json.dumps({k: v for k, v in report.items() if k != 'links'}, ensure_ascii=False, indent=2))
