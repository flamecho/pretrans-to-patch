"""Archive only title-owned custom sources/evidence before recycle-only cleanup."""
import _ptp_source_config_c2377310ae as _ptp_config
from pathlib import Path
from datetime import datetime, timedelta, timezone
import gzip
import hashlib
import json
import os
import shutil
import zipfile
HERE = Path(__file__).resolve().parent
BASE = Path(_ptp_config.value('input_04c8352d07'))
SKILL = Path(_ptp_config.value('input_c393751b3e'))
CASE = SKILL / 'project-cases/yamanote-psv-main-fan-20261205'
ROOTS = {'main': BASE / _ptp_config.value('input_a4adf1083b'), 'fan': BASE / _ptp_config.value('input_67f77ff174')}
DOCS = {'main': BASE / '解析报告/TOKYO_YAMANOTE_MAIN_汉化_20261204', 'fan': BASE / '解析报告/TOKYO_YAMANOTE_FD_MAIN标准重制_20261205'}
SKIP_TOP = {'dec', 'pkg', 'app', '_pydeps', 'diagnostic_deps', '__pycache__', 'tools'}
TEXT = {'.json', '.jsonl', '.md', '.txt', '.tsv', '.csv', '.cs', '.il'}
CODE = {'.py', '.ps1', '.cs'}

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def load(path):
    return json.loads(path.read_text('utf-8-sig'))

def log(text):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    for path in [HERE / '进度.md', Path(_ptp_config.value('input_026d17fa1e'))]:
        with path.open('a', encoding='utf-8') as stream:
            stream.write(f'\n- {stamp} · 山手线双作验收归档：{text}\n')
    print(text, flush=True)

def files(root):
    for current, dirs, names in os.walk(root, followlinks=False):
        dirs[:] = [name for name in dirs if name != '__pycache__']
        for name in names:
            yield (Path(current) / name)

def sensitive_names(path):
    return any((word in path.name.lower() for word in ('zrif', 'work.bin', 'keystone', 'license_key', 'keys.txt')))

def main():
    assert not (CASE / 'archive_manifest.json').exists(), 'Inspect a prior archive before retry.'
    CASE.mkdir(parents=True, exist_ok=True)
    secrets = []
    for root in ROOTS.values():
        for path in root.glob('*zrif*'):
            if path.is_file():
                value = path.read_bytes().strip()
                if len(value) > 64:
                    secrets.append(value)

    def allowed(path):
        if sensitive_names(path):
            return False
        data = path.read_bytes()
        return not any((secret in data for secret in secrets))
    font_root = ROOTS['fan'] / 'candidates'
    shared = BASE / 'resources/fonts/TYB_FAN_DISC_candidates_20261205'
    font_records = []
    for source in files(font_root):
        relative = source.relative_to(font_root)
        target = shared / relative
        if target.exists():
            assert sha(target) == sha(source), f'Different shared font input: {relative}'
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        font_records.append({'path': str(target), 'relative_path': relative.as_posix(), 'bytes': target.stat().st_size, 'sha256': sha(target)})
    save(HERE / 'shared_font_archive.json', font_records)
    snapshots = []
    for title, root in ROOTS.items():
        for source in files(root):
            relative = source.relative_to(root)
            if relative.parts[0] in SKIP_TOP or source.suffix.lower() not in CODE:
                continue
            if any((part in ('decompiled', 'managed_full', 'managed_inspection', 'zip_readback_v0.2.0', 'manual_overlay_restore_simulation_v0.2.0') for part in relative.parts)):
                continue
            if source.suffix.lower() == '.cs':
                continue
            if not allowed(source):
                continue
            target = CASE / 'sources' / title / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            assert sha(source) == sha(target)
            snapshots.append({'origin': str(source), 'path': target.relative_to(CASE).as_posix(), 'bytes': target.stat().st_size, 'sha256': sha(target), 'status': 'title_specific_historical_source_not_portable_or_auto_executable'})
    save(CASE / 'source_manifest.json', snapshots)
    durable = []
    for title, root in ROOTS.items():
        archive = HERE / f'{title}_semantic_and_audit_records.zip'
        assert not archive.exists()
        entries = []
        with zipfile.ZipFile(archive, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for source in files(root):
                relative = source.relative_to(root)
                if relative.parts[0] in SKIP_TOP or source.suffix.lower() not in TEXT or (not allowed(source)):
                    continue
                z.write(source, relative.as_posix())
                entries.append({'path': relative.as_posix(), 'size': source.stat().st_size, 'sha256': sha(source)})
            z.writestr('_ARCHIVE_MANIFEST.json', json.dumps(entries, ensure_ascii=False, indent=2).encode('utf-8'))
        with zipfile.ZipFile(archive) as z:
            assert z.testzip() is None
            assert len(z.namelist()) == len(set(z.namelist())) == len(entries) + 1
            for entry in entries:
                data = z.read(entry['path'])
                assert len(data) == entry['size'] and hashlib.sha256(data).hexdigest() == entry['sha256']
        durable.append({'title': title, 'path': str(archive), 'sha256': sha(archive), 'bytes': archive.stat().st_size, 'record_files': len(entries), 'uncompressed_bytes': sum((e['size'] for e in entries))})
        log(f'{title}完整语义/核验资料已压缩归档并逐成员回读：{len(entries)}文件，{archive.stat().st_size}字节。冻结译文与原生定位资料留在持久报告，不嵌入通用技能。')
    save(HERE / 'durable_archive_manifest.json', durable)
    selections = []
    main = ROOTS['main']
    for relative in ['managed_layout_independent_audit.json', 'managed_wording_refreeze_corrections.json', 'script_native_page_audit.json', 'nonbody_layout_audit.json', 'diagnostic_texture_init_20261205/startup_failure_causal_chain.json', 'diagnostic_texture_init_20261205/original_mscorlib_list_enumerator.json', 'diagnostic_texture_resource_20261205/crlf_repair_independent_verification.json', 'diagnostic_texture_resource_20261205/actual_textasset_eol_audit.json', 'revision_ui_outline_20261205/README.md']:
        path = main / relative
        if path.is_file():
            selections.append(('main', path, relative))
    for sub in ['complete_native_ui_v3', 'outline_rgba32_v022']:
        folder = main / 'revision_ui_outline_20261205' / sub
        for path in folder.glob('*.json'):
            if path.stat().st_size <= 2 * 1024 * 1024:
                selections.append(('main', path, path.relative_to(main).as_posix()))
    report = DOCS['main'] / '辞典与描边修订_20261205'
    for path in report.glob('v0.2.2_*'):
        if path.is_file() and path.suffix.lower() in ('.json', '.md', '.png'):
            selections.append(('main', path, 'durable/' + path.name))
    fan = ROOTS['fan'] / 'revision_mainstd_20261205'
    for path in fan.glob('*.json'):
        if path.stat().st_size <= 200000:
            selections.append(('fan', path, 'revision_mainstd_20261205/' + path.name))
    for folder in ['font', 'native_ui', 'resources']:
        for path in (fan / folder).glob('*.json'):
            if path.stat().st_size <= 2000000:
                selections.append(('fan', path, 'revision_mainstd_20261205/' + folder + '/' + path.name))
    for path in DOCS['fan'].glob('*.png'):
        selections.append(('fan', path, 'durable/' + path.name))
    evidence = []
    for title, source, relative in selections:
        if not allowed(source):
            continue
        target = CASE / 'evidence' / title / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            assert sha(target) == sha(source)
            continue
        shutil.copy2(source, target)
        evidence.append({'origin': str(source), 'path': target.relative_to(CASE).as_posix(), 'bytes': target.stat().st_size, 'sha256': sha(target)})
    shutil.copy2(HERE / '双作用户验收与成品保护.json', CASE / 'acceptance.json')
    save(CASE / 'evidence_manifest.json', evidence)
    save(CASE / 'local_archive_index.json', {'durable_archives': durable, 'shared_font_manifest': str(HERE / 'shared_font_archive.json'), 'main_reports': str(DOCS['main']), 'fan_reports': str(DOCS['fan']), 'closeout_reports': str(HERE), 'game_and_font_binaries_keys_and_databases_not_embedded_in_skill': True})
    entries = [{'path': p.relative_to(CASE).as_posix(), 'bytes': p.stat().st_size, 'sha256': sha(p)} for p in files(CASE)]
    save(CASE / 'archive_manifest.json', {'schema_version': 1, 'files': entries})
    for row in entries:
        assert sha(CASE / row['path']) == row['sha256']
    result = {'status': 'PASS_ARCHIVES_COPIED_AND_READ_BACK', 'case': str(CASE), 'source_files': len(snapshots), 'compact_evidence_files': len(evidence), 'case_files': len(entries), 'case_bytes': sum((e['bytes'] for e in entries)), 'durable_archives': durable, 'shared_font_inputs_verified': len(font_records), 'accepted_packages': load(HERE / '双作用户验收与成品保护.json'), 'private_license_files_excluded': True}
    save(HERE / 'archive_verification.json', result)
    state = load(HERE / 'plan.json')
    state['steps'][0]['status'] = 'completed'
    state['steps'][1]['status'] = 'in_progress'
    save(HERE / 'plan.json', state)
    log(f'已归档{len(snapshots)}份本系列专属源码和{len(evidence)}份精简证据，字库候选及许可补齐到共享字体库；技能中不含游戏、完整字库、译库或私有许可。继续补充通用说明、验证技能索引及清理门禁。')
    print(json.dumps({k: v for k, v in result.items() if k not in ('durable_archives', 'accepted_packages')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
