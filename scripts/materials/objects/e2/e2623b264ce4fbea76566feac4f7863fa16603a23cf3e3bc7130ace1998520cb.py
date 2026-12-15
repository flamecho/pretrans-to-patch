"""Separate generic guidance, title evidence and private recovery payloads."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import ast
import hashlib
import importlib.metadata
import json
from pathlib import Path
import shutil
import sys
import zipfile
import pycdlib
from closeout_support import CASE, CLOSEOUT, EXTENSION, REPORT, SKILL, WORK, save, stage

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def identity(path):
    return {'path': str(path), 'size': path.stat().st_size, 'sha256': sha(path)}

def copy_checked(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        assert sha(source) == sha(target), target
    else:
        shutil.copy2(source, target)
    assert sha(source) == sha(target)
    return identity(target)

def append_once(path, marker, addition):
    text = path.read_text('utf-8-sig')
    if marker not in text:
        with path.open('a', encoding='utf-8') as stream:
            stream.write(addition)

def make_checked_zip(path, members):
    expected = {}
    for source, name in members:
        assert name not in expected
        expected[name] = {'size': source.stat().st_size, 'sha256': sha(source)}
    if not path.exists():
        with zipfile.ZipFile(path, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for source, name in sorted(members, key=lambda pair: pair[1]):
                archive.write(source, name)
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None and len(archive.namelist()) == len(set(archive.namelist()))
        assert set(archive.namelist()) == set(expected)
        for name, item in expected.items():
            data = archive.read(name)
            assert len(data) == item['size'] and hashlib.sha256(data).hexdigest() == item['sha256']
    return {**identity(path), 'members': expected}

def update_guidance():
    entry = SKILL / 'SKILL.md'
    marker = 'references/psp-file-relative-compatibility-revisions.md'
    text = entry.read_text('utf-8-sig')
    if marker not in text:
        anchor = '## References and reusable files\n'
        assert text.count(anchor) == 1
        insertion = '\n- For compatibility-only PSP revisions, freeze the accepted native-file targets before changing the wrapper. Read [file-relative compatibility revisions](references/psp-file-relative-compatibility-revisions.md) for the optional COPY/ZLIB growth/alias extension inside the required template, complete multi-extent readback and accurate missing-artifact disposition. Do not rerasterize fonts or rewrap text to make a compatibility revision fit.\n'
        entry.write_text(text.replace(anchor, anchor + insertion, 1), 'utf-8')
    append_once(SKILL / 'references/psp-iso-patcher-template.md', 'extensions/file-copy-growth', "\n## Conditional file-copy/growth extension\n\nFor an accepted native target that grows, or a compatibility-only revision requiring supported enhanced/Joliet copies, read [file-relative compatibility revisions](psp-file-relative-compatibility-revisions.md). `assets/psp-iso-patcher-template/extensions/file-copy-growth/` adds an explicitly selected COPY/ZLIB builder, the accepted resource-free growth/alias backend and synthetic tests while reusing this template's complete main/GUI. The base builder above remains equal-length only; do not disable its guard. Establish title-specific native relocation evidence before `--allow-growth`, and independently verify all final native-file hashes and raw ownership ranges.\n")
    append_once(SKILL / 'references/psp-growing-members-and-release-validation.md', 'psp-file-relative-compatibility-revisions.md', "\n## Tested Python template extension and complete reader checks\n\nThe optional [file-copy/growth extension](psp-file-relative-compatibility-revisions.md) now supplies configurable, resource-free Python assets inside the required PSP template. Keep the native relocation gates above. Its [accepted two-title case](cases/psp-aaa-compatibility-20261207.md) records eight actual final-EXE applications and preserves the title-specific frozen-target sizes and historical artifacts. The generalized builder has separate synthetic/EXE evidence; do not substitute either proof for a new title's native tests.\n\nThe installed pycdlib `open_file_from_iso` path used here read only a parsed file's first extent. The verifier was corrected to the independently tested complete `get_file_from_iso_fp` extraction path. When reauthoring from PyCdlibIO objects, enter and retain their contexts with ExitStack through the write. Derive fixture cut points from actual member lengths; retain and re-read a failed fixture before resuming.\n")
    append_once(SKILL / 'references/reusable-assets.md', 'extensions/file-copy-growth', '\n- `assets/psp-iso-patcher-template/extensions/file-copy-growth/`: optional resource-free COPY/ZLIB project builder, the accepted logical-file/alias/append-growth runtime and reader, and portable synthetic plus optional Windows EXE tests. This extends the required PSP template; it does not disable the base equal-length guard or prove native relocation for another title. Read [compatibility-only revisions](psp-file-relative-compatibility-revisions.md). `project-cases/psp-aaa-compatibility-20261207/` keeps title-specific sources, hashes, historical input/output evidence and actual artifact disposition. Full payloads and retained input images remain in the private report archive, not the skill.\n')
    for name in ('chronostasia-psp.md', 'miyako-aw-psp-font-rasterization-20261205.md'):
        append_once(SKILL / 'references/cases' / name, 'psp-aaa-compatibility-20261207.md', '\n## Later compatibility wrapper acceptance\n\nThe user accepted a wrapper-only compatibility revision on 2026-12-07. See the [two-title compatibility case](psp-aaa-compatibility-20261207.md) for actual current retained locations, full native-file freeze evidence and closeout receipts. Earlier font/native parameters remain historical title evidence; this later work introduced no new raster settings.\n')

def main():
    acceptance = json.loads((CLOSEOUT / '成品与输入保留记录.json').read_text('utf-8'))
    assert acceptance['status'] == 'PRESERVED_EXISTING_ACCEPTED_BYTES'
    tests = WORK / 'skill_extension_validation_20261207'
    report = json.loads((tests / 'extension-test-report.json').read_text('utf-8'))
    assert report['status'] == 'PASS' and len(report['successes']) == 3 and (len(report['refusals']) == 12)
    assert report['windows_exe']['actual_gui_and_generation_passed']
    update_guidance()
    stage('通用扩展已通过3类布局、12类拒绝及真实Windows EXE/窗口/生成验证；正在归档两作专属源码、证据与私人可复现差分。')
    CASE.mkdir(parents=True, exist_ok=True)
    copied = []
    for source in sorted(WORK.glob('*.py')):
        copied.append(copy_checked(source, CASE / 'sources' / source.name))
    for key in ('chronostasia', 'miyako'):
        project = WORK / key / 'project'
        for name in ('patcher.py', 'build_windows.py', 'patcher_config.json', 'manifest.json', 'build_provenance.json', 'pyinstaller_check_manifest.json'):
            copied.append(copy_checked(project / name, CASE / 'sources' / key / name))
        retained = Path(acceptance['titles'][key]['accepted_files_directory'])
        for source in (retained / '许可证').rglob('*'):
            if source.is_file():
                copied.append(copy_checked(source, CASE / 'notices' / key / source.relative_to(retained / '许可证')))
    for source in sorted(REPORT.glob('*.json')):
        copied.append(copy_checked(source, CASE / 'evidence' / source.name))
    copied.append(copy_checked(REPORT / '交付说明.md', CASE / 'evidence/历史交付说明.md'))
    for name in ('成品与输入保留记录.json', '输入与成品位置说明.md', '通用扩展源码身份.json'):
        copied.append(copy_checked(CLOSEOUT / name, CASE / 'evidence' / name))
    for name in ('extension-test-report.json', 'exe-self-check.json', 'exe-gui.json', 'exe-apply.json'):
        copied.append(copy_checked(tests / name, CASE / 'evidence/template-extension' / name))
        copy_checked(tests / name, CLOSEOUT / '模板扩展验证' / name)
    members = [(p, 'sources/' + p.name) for p in sorted(WORK.glob('*.py'))]
    for key in ('chronostasia', 'miyako'):
        project = WORK / key / 'project'
        for name in ('patcher.py', 'patch_engine.py', 'iso_files.py', 'build_windows.py', 'patcher_config.json', 'manifest.json', 'payload.zip', 'build_provenance.json', 'pyinstaller_check_manifest.json'):
            members.append((project / name, key + '/project/' + name))
        for source in (WORK / key / 'release').rglob('*'):
            if source.is_file() and source.suffix.lower() != '.exe':
                members.append((source, key + '/release-documents/' + source.relative_to(WORK / key / 'release').as_posix()))
    recovery = make_checked_zip(CLOSEOUT / '两作兼容工具可复现源码与差分.zip', members)
    save(CLOSEOUT / '可复现归档清单.json', recovery)
    package = Path(pycdlib.__file__).resolve().parent
    dist = importlib.metadata.distribution('pycdlib')
    dependency_members = [(p, 'pycdlib/' + p.relative_to(package).as_posix()) for p in package.rglob('*') if p.is_file() and '__pycache__' not in p.parts and (p.suffix != '.pyc')]
    for relative in dist.files or []:
        name = str(relative).replace('\\', '/')
        if '.dist-info/' in name:
            source = Path(dist.locate_file(relative))
            if source.is_file() and '__pycache__' not in source.parts and (source.suffix != '.pyc'):
                dependency_members.append((source, name))
    dep_path = Path(_ptp_config.value('input_76ec75cf72'))
    dependency = make_checked_zip(dep_path, dependency_members)
    save(CLOSEOUT / '保留的独立读取依赖.json', dependency)
    save(CLOSEOUT / '原构建环境.json', {'python': sys.version, 'executable': sys.executable, 'pyinstaller': importlib.metadata.version('pyinstaller'), 'pycdlib': importlib.metadata.version('pycdlib'), 'actual_pycdlib_source_archive': str(dep_path), 'tkinter_required_for_windows_build': True, 'game_font_translation_inputs_not_changed_in_this_task': True})
    changed_docs = [SKILL / 'SKILL.md', SKILL / 'references/psp-iso-patcher-template.md', SKILL / 'references/psp-growing-members-and-release-validation.md', SKILL / 'references/reusable-assets.md', SKILL / 'references/psp-file-relative-compatibility-revisions.md', SKILL / 'references/cases/psp-aaa-compatibility-20261207.md', SKILL / 'references/cases/chronostasia-psp.md', SKILL / 'references/cases/miyako-aw-psp-font-rasterization-20261205.md']
    snapshots = [copy_checked(source, CLOSEOUT / '技能文档快照' / source.relative_to(SKILL)) for source in changed_docs]
    for source in EXTENSION.glob('*.py'):
        ast.parse(source.read_text('utf-8-sig'))
        assert not any((token in source.read_text('utf-8-sig').lower() for token in ('chronostasia', 'miyako', 'uljm06359', 'uljm06070', _ptp_config.value('input_b390a6b0f8'))))
    original_template = json.loads((WORK / 'chronostasia/project/build_provenance.json').read_text('utf-8'))['template_sources']
    for name, digest in original_template.items():
        assert sha(SKILL / 'assets/psp-iso-patcher-template' / name) == digest
    case_manifest = {'files': copied, 'generic_extension_files': [identity(p) for p in sorted(EXTENSION.glob('*.py'))], 'private_recovery_archive': identity(Path(recovery['path'])), 'game_payloads_kept_outside_skill': True}
    save(CASE / 'archive-manifest.json', case_manifest)
    save(CLOSEOUT / '技能归档清单.json', case_manifest)
    gate_paths = [Path(row['path']) for row in copied + snapshots] + [CASE / 'archive-manifest.json', CLOSEOUT / '技能归档清单.json', Path(recovery['path']), CLOSEOUT / '可复现归档清单.json', dep_path, CLOSEOUT / '保留的独立读取依赖.json', CLOSEOUT / '成品与输入保留记录.json']
    gate_paths.extend(EXTENSION.glob('*.py'))
    save(CLOSEOUT / 'archive-gate.json', {'status': 'PASS', 'files': [identity(p) for p in sorted(set(gate_paths))], 'generic_tests_passed': True, 'private_recovery_members': len(recovery['members']), 'shared_live_markdown_not_cleanup_gate': "Immutable snapshots preserve this task's edited guidance without blocking unrelated future shared edits"})
    stage(f"归档已重开逐项核验：私人可复现包{len(recovery['members'])}项；技能通用扩展4脚本与独立两作案例已入档，依赖源码/许可已保留。尚未执行回收。")
    print(json.dumps({'recovery_archive': recovery['path'], 'members': len(recovery['members']), 'case_files': len(copied), 'generic_extension': str(EXTENSION), 'dependency_archive': str(dep_path)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
