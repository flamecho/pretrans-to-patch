"""Archive this accepted title's reusable evidence before a separately scoped recycle."""
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import ast
import gzip
import hashlib
import importlib.metadata
import json
import shutil
import sys
WORK = Path(_ptp_config.value('input_b6c46b7307'))
REPORT = Path(__file__).resolve().parent
SKILL = Path(_ptp_config.value('input_f4d70cb7a4'))
CASE = SKILL / 'project-cases/akuyaku-ns-20261205'
EXPECTED_RELEASE = 'e21c4662c1cdb31fc60b223bbeabf30ce04f7052e93fc03ac20c87b6ee960afa'

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def store(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert path.read_bytes() == raw, f'Preserve different existing archive: {path}'
    else:
        path.write_bytes(raw)
    return path

def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')

def progress(message):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    for path in (REPORT / '进度记录.md', WORK / 'progress.md', Path(_ptp_config.value('input_2b5575ffc9'))):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(f'\n- {stamp}《悪役令嬢 NS》归档结项：{message}\n')

def main():
    acceptance = read(REPORT / '验收记录.json')
    final = read(WORK / 'final_zip_verification.json')
    identity = read(WORK / 'source_identity.json')
    assert acceptance['accepted'] and acceptance['cleanup_authorized']
    assert acceptance['accepted_patch_sha256'] == EXPECTED_RELEASE == final['archive_sha256']
    assert sha(Path(final['archive'])) == EXPECTED_RELEASE
    for folder in ('sources', 'evidence', 'closeout'):
        (CASE / folder).mkdir(parents=True, exist_ok=True)
    durable = REPORT / '归档资料'
    durable.mkdir(exist_ok=True)
    for source in sorted(WORK.glob('*.py')):
        raw = source.read_bytes()
        compile(raw, str(source), 'exec')
        text = raw.decode('utf-8-sig')
        assert _ptp_config.value('input_467cfb3ba1') not in text
        tree = ast.parse(text)
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant):
                names = [target.id.lower() for target in node.targets if isinstance(target, ast.Name)]
                value = node.value.value
                if any((any((part in name for part in ('secret', 'password', 'key'))) for name in names)):
                    assert not (isinstance(value, str) and len(value) >= 32 and all((char in '0123456789abcdefABCDEF' for char in value))), source.name
        store(CASE / 'sources' / source.name, raw)
    legacy = Path(_ptp_config.value('input_5d2e109043'))
    parsed = ast.parse(legacy.read_text(encoding='utf-8-sig'))
    names = next((ast.literal_eval(node.value) for node in parsed.body if isinstance(node, ast.Assign) and any((isinstance(t, ast.Name) and t.id == 'NAME_TRANSLATIONS' for t in node.targets))))
    store(CASE / 'evidence/legacy-name-map.json', json_bytes({'source': str(legacy), 'source_sha256': sha(legacy), 'meaning': 'Historical title-specific glossary only; pattern scanner not reused as final writer.', 'NAME_TRANSLATIONS': names}))
    compact = ['source_identity.json', 'strict_csr_summary.json', 'strict_intake_summary.json', 'font_inventory.json', 'font_sources.json', 'font_approval.json', 'frozen_text_hashes.json', 'frozen_native.json', 'frozen_tables.json', 'frozen_ui.json', 'translation_supplements.json', 'translation_proofreading.json', 'layout_summary.json', 'layout_review_record.json', 'native_surface_disposition.json', 'revision_v0.2.1_changes.json', 'build_summary.json', 'final_zip_verification.json', 'generic_zip_verification.json', 'ui_unreadable_objects.json']
    for filename in compact:
        store(CASE / 'evidence' / filename, (WORK / filename).read_bytes())
    for filename in ('验收记录.json', 'guarded_zip_readback.json'):
        store(CASE / 'evidence' / filename, (REPORT / filename).read_bytes())
    for image in (WORK / 'font_previews').glob('*.png'):
        store(CASE / 'evidence/previews' / image.name, image.read_bytes())
    for source in (WORK / 'donor_notices').iterdir():
        if source.is_file():
            store(CASE / 'evidence/donor-notices' / source.name, source.read_bytes())
    font_dir = Path(_ptp_config.value('input_fe4dc53886'))
    for filename in ('LICENSE.txt', '来源与校验.json'):
        store(CASE / 'evidence/font-source' / filename, (font_dir / filename).read_bytes())
    ledger_names = ['frozen_story.json', 'story_layout.json', 'strict_csr_records.json', 'strict_text_ledger_candidates.json', 'metadata_literals.json', 'metadata_japanese_candidates.json', 'game_literal_xrefs.json', 'game_literal_xrefs_fullspan.json', 'layout_phrase_review.json', 'ui_all_string_candidates.json', 'romfs_inventory.json']
    durable_records = []
    for filename in ledger_names:
        original = WORK / filename
        raw = original.read_bytes()
        archived = store(durable / (filename + '.gz'), gzip.compress(raw, mtime=0))
        assert gzip.decompress(archived.read_bytes()) == raw
        durable_records.append({'source': str(original), 'path': str(archived), 'original_sha256': hashlib.sha256(raw).hexdigest(), 'sha256': sha(archived), 'original_bytes': len(raw)})
    for source in sorted(WORK.glob('*.asm')) + [WORK / 'il2cpp_analysis/dump.cs', WORK / 'il2cpp_analysis/config.json']:
        raw = source.read_bytes()
        archived = store(durable / (source.name + '.gz'), gzip.compress(raw, mtime=0))
        assert gzip.decompress(archived.read_bytes()) == raw
        durable_records.append({'source': str(source), 'path': str(archived), 'original_sha256': hashlib.sha256(raw).hexdigest(), 'sha256': sha(archived), 'original_bytes': len(raw)})
    for source in (WORK / 'audit_v0.2.0_pre_fallback').iterdir():
        if source.is_file():
            archived = store(durable / 'v0.2.0' / source.name, source.read_bytes())
            durable_records.append({'source': str(source), 'path': str(archived), 'sha256': sha(archived)})
    versions = {}
    for package in ('UnityPy', 'fonttools', 'Pillow', 'capstone', 'unicorn', 'jieba', 'lz4', 'opencc-python-reimplemented', 'rapidfuzz', 'pycryptodome'):
        try:
            versions[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            versions[package] = 'not reported by importlib.metadata'
    utility = WORK / 'il2cpp_analysis/Il2CppDumper.exe'
    external_tools = [p for p in (Path(_ptp_config.value('input_a7b1585944')), Path(_ptp_config.value('input_85a17cd362'))) if p.is_file() and sha(p) == sha(utility)]
    assert external_tools, 'Preserve the reusable analysis utility before recycling its only copy'
    store(CASE / 'evidence/dependencies.json', json_bytes({'python': sys.version, 'packages': versions, 'Il2CppDumper': {'sha256': sha(utility), 'retained_external_identical_copies': [str(p) for p in external_tools]}, 'source_readers': _ptp_config.value('input_047f3a8227'), 'keys': 'External user-owned key paths remain external; no keyset or decrypted executable archived in skill.'}))
    status = "# Historical source snapshots — not a standalone rebuild environment\n\nAccepted target: Akuyaku NS Japanese base v1.0.0, final patch v0.2.1.\nThese files are byte-identical historical snapshots. Paths, addresses, selectors,\ncounts, terms and font/wrap choices apply only to this input. Do not execute the\nbuilders from this skill folder; they derive WORK from their own location.\n\n- csr_native.py/audit_surfaces.py: strict title-local command grammar, complete\n  flow/speaker inventory and reversible string writing; not a universal CSR tool.\n- freeze_translations.py/layout_text.py: source-asserted wording corrections and\n  separate semantic soft-break policy. Legacy NAME_TRANSLATIONS is preserved in\n  evidence/legacy-name-map.json; future adapters should load a checked data file\n  rather than import an entire historical builder for its dictionary.\n- inventory_fonts.py/preview_fonts.py/fetch_font_candidates.py: actual embedded\n  outline inspection, native-size/common-baseline previews and pinned official\n  source acquisition. Font files/licenses remain in the shared cache.\n- inspect_source.py: exact input inventory/selected extraction; imports the\n  sibling extraction skill and external user-owned keys. It suppresses an old\n  helper's content-key stdout. No keys, original executable or full resources\n  are included here. Dependencies and utility hashes are in dependencies.json.\n- prepare_review.py: superseded pattern-scan triage, not the final 9806-record\n  parser. Its old count/name-lookback assumptions must not be reused to write.\n- native_inspect.py/literal_xrefs.py: title-bound ARM64/MOD0/GOT analysis. The\n  full-span option fixed the missed constructor cluster; linear references are\n  leads, not proof of dead code or runtime managed-string initialization.\n- build_revision.py/verify_revision.py: same-index metadata-pool append,\n  text/font whitelist and final-ZIP/inverse readback. Reused bundles still need\n  independent verification. Never overwrite an existing release ZIP.\n- finalize_delivery.py: historical pre-acceptance report generator, NOT the\n  current acceptance/cleanup status; do not rerun it after closeout.\n\nAll dynamic names, control commands, true page/branch boundaries and original\ninputs require fresh assertions if any source revision changes. Runtime checks\nwere not performed by the agent. Full frozen text/method/disassembly evidence\nis in the durable project report's 归档资料 folder, not the skill entrypoint.\n"
    store(CASE / 'sources/STATUS.md', status.encode('utf-8'))
    store(durable / '归档索引.json', json_bytes({'files': durable_records, 'accepted_patch_sha256': EXPECTED_RELEASE}))
    files = []
    for subtree in ('sources', 'evidence'):
        for path in sorted((CASE / subtree).rglob('*')):
            if path.is_file():
                files.append({'path': path.relative_to(CASE).as_posix(), 'bytes': path.stat().st_size, 'sha256': sha(path)})
    archive_manifest = {'schema_version': 1, 'status': 'PASS', 'case': 'akuyaku-ns-20261205', 'accepted_patch_sha256': EXPECTED_RELEASE, 'historical_source_snapshots_not_drop_in_tools': True, 'excluded': ['game images', 'executables', 'keysets', 'SQLite database', 'original bundles/fonts', 'release ZIPs'], 'files': files, 'durable_ledgers': str(durable / '归档索引.json')}
    store(CASE / 'archive-manifest.json', json_bytes(archive_manifest))
    for row in files:
        assert sha(CASE / row['path']) == row['sha256']
    for row in durable_records:
        assert sha(Path(row['path'])) == row['sha256']
    protected = []
    release_dir = Path(final['archive']).parent
    for path in sorted(release_dir.glob('*悪役令嬢*')):
        candidates = sorted(path.rglob('*')) if path.is_dir() else [path]
        for leaf in candidates:
            if leaf.is_file():
                protected.append({'path': str(leaf), 'bytes': leaf.stat().st_size, 'sha256': sha(leaf)})
    input_observations = []
    for key in ('source', 'donor'):
        item = identity[key]
        path = Path(item['path'])
        if path.exists():
            assert sha(path) == item['sha256']
            protected.append({'path': str(path), 'bytes': path.stat().st_size, 'sha256': item['sha256']})
            input_observations.append({'role': key, 'path': str(path), 'status': 'present_hash_verified', 'sha256': item['sha256']})
        else:
            input_observations.append({'role': key, 'path': str(path), 'status': 'already_absent_at_closeout', 'historical_sha256': item['sha256'], 'moved_by_this_closeout': False, 'searched_or_restored': False})
    for path in sorted(font_dir.iterdir()):
        if path.is_file():
            protected.append({'path': str(path), 'bytes': path.stat().st_size, 'sha256': sha(path)})
    protected_file = CASE / 'closeout/protected-files.json'
    store(protected_file, json_bytes({'files': protected, 'input_observations': input_observations, 'release_directory_untouched': True}))
    immutable = [CASE / row['path'] for row in files]
    immutable.extend((Path(row['path']) for row in durable_records))
    immutable.extend([CASE / 'archive-manifest.json', durable / '归档索引.json', protected_file])
    for name in ('SKILL.md', 'references/strict-scenario-and-donor-intake.md', 'references/native-system-text.md', 'references/unity-embedded-font-readback.md', 'references/reusable-assets.md', 'references/cases/akuyaku-ns-20261205.md', 'scripts/_lib/guarded_zip.py', 'scripts/test_guarded_zip.py', 'scripts/verify_switch_patch_zip.py', 'scripts/test_switch_zip_scope.py'):
        immutable.append(SKILL / name)
    gate = {'status': 'PASS', 'archive_files': len(files), 'durable_records': len(durable_records), 'files': [{'path': str(p), 'sha256': sha(p)} for p in immutable]}
    store(CASE / 'closeout/archive-gate.json', json_bytes(gate))
    progress(f'可复用源码及紧凑证据{len(files)}项已归档技能文件夹，{len(durable_records)}项完整台账/反汇编证据已保存持久报告并逐项校验；所有现存成品、原NSP/供库及共享字体散列已冻结。下一步仅将本作临时目录移入OS回收站。')
    print(json.dumps({'status': 'PASS', 'skill_archive_files': len(files), 'durable_records': len(durable_records), 'protected_files': len(protected), 'accepted_release_sha256': EXPECTED_RELEASE}, ensure_ascii=False))
if __name__ == '__main__':
    main()
