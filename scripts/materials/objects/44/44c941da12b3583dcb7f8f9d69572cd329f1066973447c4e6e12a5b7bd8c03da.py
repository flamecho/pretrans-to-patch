"""SRX Rev accepted closeout: archive scoped code/evidence before OS recycling."""
from __future__ import annotations
import _ptp_source_config_af7950bb33 as _ptp_config
import gzip
import hashlib
import importlib.metadata
import json
import os
import shutil
import sys
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
HERE = Path(__file__).resolve().parent
REPORT = HERE.parent
WORK = Path(_ptp_config.value('input_aa98e6dfd4'))
SKILL = Path(_ptp_config.value('input_687ed88a9f'))
CASE = SKILL / 'project-cases/srx-rev-psv-20261205'
OUTPUT = Path(_ptp_config.value('input_32f486fd8c'))
ORIGINAL = Path(_ptp_config.value('input_d32b3be0a7'))
DB = Path(_ptp_config.value('input_c80cf9904c'))
FONT = Path(_ptp_config.value('input_b6f1596295'))
TARGET_NAMES = ['__pycache__', 'app', 'candidates', 'database', 'dec', 'deployment_check', 'diagnosis_20261205', 'font', 'native', 'native_v0_1_2', 'package_readback', 'pydeps', 'research', 'source', 'stage', 'translated', 'vita3k_manual_20261205', 'vita3k_v012_20261205']

def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def dump(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', 'utf-8')

def stamp():
    return datetime.now(timezone(timedelta(hours=8))).isoformat()

def progress(message):
    entry = '\n- ' + stamp() + ' PSV SRX Rev结项：' + message + '\n'
    for p in [WORK / '进度.md', Path(_ptp_config.value('input_9e194e29db'))]:
        with p.open('a', encoding='utf-8') as f:
            f.write(entry)

def collect(root):
    """Inventory with hashes; reject junctions/reparse points and hardlinked copies."""
    root = Path(root)
    if root.resolve(strict=True) != root or root.parent != WORK or root.name not in TARGET_NAMES:
        raise ValueError(('outside allowed direct-child scope', root))
    for p in [root, *root.parents]:
        if getattr(p.lstat(), 'st_file_attributes', 0) & 1024:
            raise ValueError(('reparse ancestor', p))
    rows = []
    directories = 1
    for directory, subdirs, files in os.walk(root, followlinks=False):
        for leaf in subdirs + files:
            p = Path(directory) / leaf
            if getattr(p.lstat(), 'st_file_attributes', 0) & 1024:
                raise ValueError(('reparse entry', p))
        directories += len(subdirs)
        for name in files:
            p = Path(directory) / name
            if p.stat().st_nlink != 1:
                raise ValueError(('hardlinked cleanup target', p))
            rows.append([p.relative_to(root).as_posix(), p.stat().st_size, sha(p)])
    rows.sort()
    data = '\n'.join((json.dumps(row, ensure_ascii=False, separators=(',', ':')) for row in rows)).encode('utf-8')
    return ({'path': str(root), 'files': len(rows), 'directories': directories, 'bytes': sum((r[1] for r in rows)), 'listing_sha256': hashlib.sha256(data).hexdigest()}, data)

def main():
    sys.stdout.reconfigure(encoding='utf-8')
    assert not (HERE / 'archive-gate.json').exists()
    CASE.mkdir(parents=True, exist_ok=True)
    entries = []

    def retain(source, relative):
        source = Path(source)
        dest = CASE / relative
        assert source.suffix.lower() not in ['.bin', '.elf', '.otf', '.pvf', '.cpk', '.pkg', '.sqlite', '.suprx']
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
        assert sha(source) == sha(dest)
        entries.append({'path': str(dest), 'relative_path': dest.relative_to(CASE).as_posix(), 'size': dest.stat().st_size, 'sha256': sha(dest), 'source': str(source)})
    for p in sorted(WORK.glob('*.py')):
        retain(p, 'sources/' + p.name)
    for p in sorted((WORK / 'diagnosis_20261205').glob('*.py')):
        retain(p, 'sources/diagnosis/' + p.name)
    old_builder = REPORT / '本作构建与检查源码/build_native_v0_1_1.py'
    if old_builder.exists():
        retain(old_builder, 'sources/history/build_native_v0_1_1.py')
    for name in ['translation_summary.json', 'resource_report.json', 'source_sfo.json', 'native_font_faces.json', 'text_inventory_summary.json', 'final_verification.json']:
        retain(WORK / name, 'evidence/' + name)
    for folder, names in {'font': ['font_report.json', 'required_final_characters.txt'], 'native': ['native_report.json', 'independent_native_report.json'], 'native_v0_1_2': ['native_report.json', 'dump_reader_verification.json']}.items():
        for name in names:
            retain(WORK / folder / name, 'evidence/' + folder + '/' + name)
    for p in sorted((REPORT / '字体预览').iterdir()):
        if p.is_file():
            retain(p, 'evidence/font_preview/' + p.name)
    for p in sorted((REPORT / '启动故障_20261205').iterdir()):
        if p.is_file() and p.suffix.lower() in ['.json', '.md', '.txt', '.log']:
            retain(p, 'evidence/startup/' + p.name)
    retain(WORK / 'database/LICENSE', 'evidence/licenses/translation_LICENSE.txt')
    retain(WORK / 'database/说明.txt', 'evidence/licenses/translation_notice.txt')
    retain(FONT / 'LICENSE.txt', 'evidence/licenses/font_OFL.txt')
    retain(HERE / 'archive_case.py', 'sources/closeout/archive_case.py')
    for name in ['recycle_workspace.ps1', 'recycle_only_native.cs']:
        if (HERE / name).exists():
            retain(HERE / name, 'sources/closeout/' + name)
    deps = [{'name': d.metadata['Name'], 'version': d.version} for d in importlib.metadata.distributions(path=[str(WORK / 'pydeps')])]
    dump(CASE / 'evidence/dependencies.json', {'python': sys.version, 'project_local_distributions': sorted(deps, key=lambda r: r['name']), 'additional_environment_libraries': ['Pillow', 'numpy', 'jieba'], 'note': 'Version ledger, not a lock or a promise that old paths still exist.'})
    entries.append({'path': str(CASE / 'evidence/dependencies.json'), 'relative_path': 'evidence/dependencies.json', 'size': (CASE / 'evidence/dependencies.json').stat().st_size, 'sha256': sha(CASE / 'evidence/dependencies.json')})
    dump(CASE / 'archive-manifest.json', {'schema_version': 1, 'recorded_at': stamp(), 'scope': 'Historical title-only source snapshots and compact evidence; no game/firmware binaries, keys or release ZIPs.', 'entries': entries})
    private = HERE / '本作私有复现资料.zip'
    private_sources = sorted(WORK.glob('*.py')) + sorted(WORK.glob('*.json'))
    private_sources += [p for folder in ['source', 'translated', 'font', 'native', 'native_v0_1_2', 'diagnosis_20261205'] for p in (WORK / folder).rglob('*') if p.is_file() and p.suffix.lower() in ['.py', '.json', '.lua', '.txt', '.md', '.log']]
    private_rows = []
    for p in private_sources:
        private_rows.append({'path': p.relative_to(WORK).as_posix(), 'size': p.stat().st_size, 'sha256': sha(p)})
    if not private.exists():
        with zipfile.ZipFile(private, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for p in private_sources:
                z.write(p, p.relative_to(WORK).as_posix())
            z.writestr('archive-manifest.json', json.dumps({'files': private_rows}, ensure_ascii=False, indent=2))
    with zipfile.ZipFile(private) as z:
        assert z.testzip() is None
        for r in private_rows:
            assert hashlib.sha256(z.read(r['path'])).hexdigest() == r['sha256']
    protected = []
    releases = [p for p in OUTPUT.iterdir() if p.is_file() and 'スカーレッドライダーゼクス' in p.name]
    original_inputs = ([p for p in ORIGINAL.iterdir() if p.is_file()] if ORIGINAL.exists() else [WORK / 'game.pkg', WORK / 'work.bin']) + [DB]
    shared = [FONT / 'SourceHanSerifSC-Regular.otf', FONT / 'LICENSE.txt']
    for p in releases + original_inputs + shared:
        protected.append({'path': str(p), 'bytes': p.stat().st_size, 'sha256': sha(p)})
    expected = {'[PSV-JP]スカーレッドライダーゼクス Rev_v0.1.2_Vita3K手动覆盖_待复测_20261205.zip': '7e8819c019756a88b2de916dde9674c4a2c274f5a77f61c8e8722cd004ed9594', '[PSV-JP]スカーレッドライダーゼクス Rev_v0.1.2_启动修正小包_待复测_20261205.zip': '4efbfda0907559ae173964602f5df03843aa8606685801714083a7287c46ef71'}
    for name, digest in expected.items():
        assert sha(OUTPUT / name) == digest
        with zipfile.ZipFile(OUTPUT / name) as z:
            assert z.testzip() is None
    assert sha(DB) == '93947d14f69fb444c896be65480c362954e3d1231b43080ed70cf285e6a08174'
    pkg = next((p for p in original_inputs if p.suffix == '.pkg'))
    assert sha(pkg) == '19c218cecf057916864ae82ac467c97a6ef33a7a92288aacd7c79133316dda11'
    dump(HERE / 'protected-files.json', protected)
    acceptance = {'status': 'USER_ACCEPTED', 'user_accepted': True, 'accepted_at': '2026-12-05', 'evidence': 'User explicitly said 已验收 and requested skill archival/OS recycle closeout.', 'version': '0.1.2', 'target': 'Vita3K manual app overlay / PCSG00745', 'agent_launched_game_or_emulator': False, 'runtime_tested_by_agent': False, 'runtime_tested': False, 'all_routes_tested': False, 'hardware_runtime_verified': False, 'filename_policy': 'Retain accepted ZIP filenames/bytes/hashes unchanged; separate acceptance supersedes 待复测 label.', 'releases': [r for r in protected if r['path'] in [str(OUTPUT / n) for n in expected]], 'known_limits': ['Image text excluded.', 'Independently signed OS trophy metadata original.', 'Donor machine translation not fully proofread; original notices retained.'], 'live_installation_observation': 'Historical app/PCSG00745/eboot.bin path unavailable at closeout; no restore, path search or mutation requested/performed.', 'original_input_observation': 'Original game directory became unavailable during closeout; matching PKG hardlink and work.bin in task root are preserved with hashes. Translation archive remains at supplied path. No search or reconstruction of moved paths.'}
    dump(REPORT / '用户验收记录_20261205.json', acceptance)
    dump(CASE / 'evidence/user_acceptance.json', acceptance)
    targets = []
    for name in TARGET_NAMES:
        record, listing = collect(WORK / name)
        listing_path = HERE / (name + '-recycled-file-list.jsonl.gz')
        listing_path.write_bytes(gzip.compress(listing, mtime=0))
        record['file_listing'] = str(listing_path)
        targets.append(record)
        print(json.dumps({'inventory': name, 'files': record['files'], 'bytes': record['bytes']}), flush=True)
    gate_files = [private, CASE / 'archive-manifest.json', REPORT / '用户验收记录_20261205.json', HERE / 'protected-files.json']
    gate_files += [Path(r['path']) for r in entries]
    gate_files += [CASE / 'evidence/user_acceptance.json']
    gate_files += [SKILL / 'scripts/verify_vita_fself_dump_view.py', SKILL / 'scripts/test_vita_fself_dump_view.py', SKILL / 'references/vita-pvf-lua-and-self-debugging.md', SKILL / 'references/cases/srx-rev-psv-20261205.md']
    dump(HERE / 'archive-gate.json', {'status': 'PASS', 'time': stamp(), 'skill_archive_files': len(entries), 'private_archive_entries': len(private_rows), 'files': [{'path': str(p), 'sha256': sha(p)} for p in gate_files]})
    config = {'schema_version': 1, 'action': 'os_recycle_only', 'allowed_root': str(WORK), 'archive_gate': str(HERE / 'archive-gate.json'), 'targets': targets, 'protected_hashes': protected, 'protected_inventory': [], 'protected_paths': [str(ORIGINAL), str(DB.parent), str(OUTPUT), str(SKILL), str(REPORT), _ptp_config.value('input_7c22cad842'), _ptp_config.value('input_f6f662dec9'), str(WORK / 'game.pkg'), str(WORK / 'work.bin'), str(WORK / 'main.elf'), str(WORK / 'compiler')]}
    dump(HERE / 'cleanup-manifest.json', config)
    dump(HERE / 'pre-recycle-summary.json', {'status': 'ARCHIVE_VERIFIED', 'targets': len(targets), 'files': sum((r['files'] for r in targets)), 'bytes': sum((r['bytes'] for r in targets)), 'private_archive': str(private), 'skill_case': str(CASE), 'protected_files': len(protected), 'root_inputs_and_source_code_retained': True})
    progress(_ptp_config.value('text_data_265ad464cf'))
    print((HERE / 'pre-recycle-summary.json').read_text('utf-8'), flush=True)
if __name__ == '__main__':
    main()
