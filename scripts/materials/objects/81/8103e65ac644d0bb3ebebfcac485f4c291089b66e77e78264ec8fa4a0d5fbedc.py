"""Archive accepted Digit source snapshots and compact, hashed evidence."""
from __future__ import annotations
import _ptp_source_config_af7950bb33 as _ptp_config
from datetime import datetime, timezone, timedelta
from pathlib import Path
import gzip
import hashlib
import json
import os
import shutil
import zipfile
ROOT = Path(_ptp_config.value('input_a88599f2bf'))
SKILL = Path(_ptp_config.value('input_4d848f7222'))
CASE = SKILL / 'project-cases/digit-ns-20261206'
CLOSEOUT = ROOT / '解析报告/[NS-JP]数乱digit_归档清理_20261206'
REPORTS = {'v110': ROOT / '解析报告/[NS-JP]数乱digit_补译字体排版_20261206', 'v111': ROOT / '解析报告/[NS-JP]数乱digit_软换行复核_20261206'}
WORKS = {'font-and-translation': ROOT / _ptp_config.value('input_eea036fc1b'), 'wrap-only': ROOT / _ptp_config.value('input_a998508fe7')}
RELEASE = Path(_ptp_config.value('input_a93627305b'))
EXPECTED_SHA = 'e7cb0b5f2e33654ac34155a08bec98b0dfae01480f0fce9188a6d62e8f309aa3'

def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')

def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf8')

def progress(text):
    for path in (CLOSEOUT / '进度.md', Path(_ptp_config.value('input_d5ddbd6981'))):
        with path.open('a', encoding='utf8') as stream:
            stream.write(f'\n- {now()}《数乱digit》验收归档：{text}\n')

def copy_verified(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    assert not target.exists(), target
    shutil.copyfile(source, target)
    assert digest(source) == digest(target)
    return {'source': str(source), 'destination': str(target), 'bytes': target.stat().st_size, 'sha256': digest(target)}

def main():
    assert digest(RELEASE) == EXPECTED_SHA
    assert not CASE.exists()
    CASE.mkdir(parents=True)
    acceptance = {'recorded_at': now(), 'accepted_release': {'path': str(RELEASE), 'bytes': RELEASE.stat().st_size, 'sha256': EXPECTED_SHA}, 'user_acceptance': {'status': 'accepted', 'message': '已验收。请完善 Pretrans to Patch 技能……随后清理……移到回收站，不要永久删除。'}, 'runtime_tested_by_agent': False, 'title_id': '01009A60205DE000', 'build_id': '9444CA65885DA9828C57BFCDF369C0301B748947000000000000000000000000'}
    save(CLOSEOUT / 'user-acceptance.json', acceptance)
    save(CASE / 'release-identity.json', acceptance)
    sources = []
    durable = []
    for label, work in WORKS.items():
        assert work.is_dir()
        for path in sorted(work.iterdir()):
            if not path.is_file():
                continue
            if path.suffix.lower() in ('.py', '.ps1', '.cs'):
                sources.append(copy_verified(path, CASE / 'sources' / label / path.name))
            elif path.suffix.lower() in ('.json', '.txt', '.gz', '.png') and path.name != 'main.disasm.txt':
                durable.append(copy_verified(path, CLOSEOUT / 'durable-work-evidence' / label / path.name))
        disassembly = work / 'main.disasm.txt'
        if disassembly.exists():
            output = CLOSEOUT / 'durable-work-evidence' / label / 'main.disasm.txt.gz'
            output.parent.mkdir(parents=True, exist_ok=True)
            raw = disassembly.read_bytes()
            output.write_bytes(gzip.compress(raw, compresslevel=9, mtime=0))
            assert gzip.decompress(output.read_bytes()) == raw
            durable.append({'source': str(disassembly), 'destination': str(output), 'bytes': output.stat().st_size, 'sha256': digest(output), 'uncompressed_sha256': hashlib.sha256(raw).hexdigest()})
    for filename in ('digit_scd.py', 'digit_extract.py', 'digit_font_zh.py', 'digit_font_native.cs', 'digit_names_zh.py', 'digit_ui_zh.py', 'build_digit_patch.py'):
        sources.append(copy_verified(ROOT / 'tools' / filename, CASE / 'sources/workspace-tools' / filename))
    selected = {'v110': ('最终交付报告.md', 'font-preview-approval.json', 'font-preview-manifest-r2-bold700.json', 'font-provenance.json', 'complete-font-independent-verification.json', 'full-font-bake-manifest.json', 'core-build-validation.json', 'script-build-validation.json', 'final-package-verification.json', 'source-baseline-intake.json', 'source-verification.json', 'ui-container-carrier-audit.json', 'native-ui-translation-ledger.json', 'layout-plan-summary.json', 'eden-installation.json'), 'v111': ('最终交付报告.md', 'baseline-wrap-census.json', 'layout-23-summary.json', 'semantic-review-freeze.json', 'layout-23-phrase-review.json', 'layout-23-special-review.json', 'layout-23-short-review.json', 'script-build-validation.json', 'final-package-verification.json', 'eden-installation.json')}
    evidence = []
    for version, names in selected.items():
        for name in names:
            path = REPORTS[version] / name
            destination = CASE / 'evidence' / version / name
            if path.stat().st_size > 256 * 1024 and path.suffix == '.json':
                destination = destination.with_suffix('.json.gz')
                destination.parent.mkdir(parents=True, exist_ok=True)
                raw = path.read_bytes()
                destination.write_bytes(gzip.compress(raw, compresslevel=9, mtime=0))
                assert gzip.decompress(destination.read_bytes()) == raw
                evidence.append({'source': str(path), 'destination': str(destination), 'bytes': destination.stat().st_size, 'sha256': digest(destination), 'uncompressed_sha256': hashlib.sha256(raw).hexdigest()})
            else:
                evidence.append(copy_verified(path, destination))
    previews = REPORTS['v110'] / 'previews'
    for name in ('ten-glyph-dialogue-20261206-r2-bold700.png', 'ten-glyph-entry-20261206.png', 'ten-glyph-name-20261206.png', 'ten-glyph-name_white-20261206.png', 'final-dds-layout-check.png'):
        evidence.append(copy_verified(previews / name, CASE / 'evidence/previews' / name))
    fonts = ROOT / 'resources/fonts/DigitCandidates_20261206'
    for name in ('LICENSE.txt', 'LICENSE-LXGWWenKai.txt', 'font-provenance.json', 'official-source-verification.json', 'wenkai-official-release.json'):
        evidence.append(copy_verified(fonts / name, CASE / 'font-notices' / name))
    with zipfile.ZipFile(RELEASE) as package:
        for name in package.namelist():
            if name.startswith('文档/licenses/') or name == '文档/译库原始说明.txt':
                target = CASE / 'notices' / name.rsplit('/', 1)[1]
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(package.read(name))
    save(CLOSEOUT / 'archived-work-files.json', {'files': durable, 'file_count': len(durable)})
    save(CASE / 'durable-evidence-index.json', {'project_archive': str(CLOSEOUT / 'durable-work-evidence'), 'manifest': str(CLOSEOUT / 'archived-work-files.json'), 'manifest_sha256': digest(CLOSEOUT / 'archived-work-files.json'), 'reports': {key: str(value) for key, value in REPORTS.items()}, 'note': 'Large frozen text/provenance ledgers remain in durable project reports. Snapshots retain historical absolute paths and are not portable commands.'})
    save(CLOSEOUT / 'archive-copy-verification.json', {'status': 'COPIED_FILES_HASH_VERIFIED', 'recorded_at': now(), 'skill_case': str(CASE), 'source_snapshots': sources, 'compact_evidence': evidence, 'durable_files': len(durable), 'accepted_release_sha256': digest(RELEASE), 'exclusions': ['game images, NCA/NSO/ELF, full native atlas and native BIN resources, keys, hactool logs, databases, font files, release ZIPs']})
    state_path = REPORTS['v111'] / 'task-state.json'
    state = json.loads(state_path.read_text('utf8'))
    state.update(status='USER_ACCEPTED_ARCHIVING', recorded_at=now(), final_release_accepted=True, user_acceptance_message='已验收', runtime_tested=False, acceptance_record=str(CLOSEOUT / 'user-acceptance.json'), pending='Archive and authorized Recycle Bin cleanup')
    save(state_path, state)
    progress(f'源码快照{len(sources)}份、精选证据和字体许可已复制并核对哈希；{len(durable)}份完整工作台账移到持久报告归档，成品SHA256复核一致。')
    print(json.dumps({'source_snapshots': len(sources), 'compact_evidence': len(evidence), 'durable_files': len(durable), 'skill_case': str(CASE)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
