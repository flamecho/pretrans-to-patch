raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_0ffdd27a63 as _ptp_config
import hashlib
import json
import sys
import zipfile
from pathlib import Path
WORK = Path(_ptp_config.value('input_cfc67d131b'))
sys.path.insert(0, str(WORK))
import build_release as b
from plan_semantic_reflow import BASE, PROPOSAL
OUTPUT = b.OUTPUT / '[NS-JP]Vinculum Hearts ～アイリス魔法学園～_v1.4.0_简体中文补丁_v1.3_霞鹜晰黑_20261204.zip'
TEMP = OUTPUT.with_suffix('.partial.zip')
REPORT = b.DURABLE / '静态排版验收_v1.3_20261204.json'
with zipfile.ZipFile(BASE) as _baseline:
    README_NAME = next((name for name in _baseline.namelist() if name.startswith('README_')))
SUMS_NAME = 'SHA256SUMS.txt'

def sha256(data):
    return hashlib.sha256(data).hexdigest()

def build():
    proposal = json.loads(PROPOSAL.read_text(encoding='utf-8'))
    changes = {(entry['file'], entry['ordinal']): entry['after'] for entry in proposal['changed_records']}
    modified_members = set()
    release_hashes = {}
    expected_members = []
    csr_validation = {}
    if OUTPUT.exists() or TEMP.exists():
        raise FileExistsError(OUTPUT if OUTPUT.exists() else TEMP)
    try:
        with zipfile.ZipFile(BASE, 'r') as source_zip:
            original_names = source_zip.namelist()
            if len(original_names) != len(set(original_names)):
                raise AssertionError('baseline has duplicate ZIP members')
            expected_members = list(original_names)
            with zipfile.ZipFile(TEMP, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as output_zip:
                for info in source_zip.infolist():
                    name = info.filename
                    data = source_zip.read(name)
                    if name == SUMS_NAME:
                        continue
                    if name == README_NAME:
                        suffix = _ptp_config.value('text_data_ad295875e3')
                        data += suffix.encode('utf-8')
                    elif name.startswith(b.CSR_PREFIX) and name.lower().endswith('.csr'):
                        file_name = name.rsplit('/', 1)[-1]
                        records, labels = b.parse_csr(data)
                        b.verify_flow(records)
                        changed_here = 0
                        for ordinal, record in enumerate(records):
                            replacement = changes.get((file_name, ordinal))
                            if replacement is None:
                                continue
                            if 'text' not in record:
                                raise AssertionError(f'proposal targets non-text record {file_name}:{ordinal}')
                            before = record['text']
                            if b.clean_text(before) != b.clean_text(replacement):
                                raise AssertionError(f'translation body changed {file_name}:{ordinal}')
                            if before.count('\x01') != replacement.count('\x01'):
                                raise AssertionError(f'soft-wrap count changed {file_name}:{ordinal}')
                            if len(before.encode('utf-8')) != len(replacement.encode('utf-8')):
                                raise AssertionError(f'serialized field length changed {file_name}:{ordinal}')
                            record['text'] = replacement
                            changed_here += 1
                        if changed_here:
                            rebuilt = b.serialize_csr(data, records, labels)
                            if len(rebuilt) != len(data):
                                raise AssertionError(f'CSR byte length changed: {file_name}')
                            reparsed, reparsed_labels = b.parse_csr(rebuilt)
                            b.verify_flow(reparsed)
                            if list(labels.items()) != list(reparsed_labels.items()):
                                raise AssertionError(f'CSR labels changed: {file_name}')
                            for ordinal, (old, new) in enumerate(zip(records, reparsed)):
                                old_semantic = {key: value for key, value in old.items() if key not in {'new_relative'}}
                                if old_semantic != new:
                                    raise AssertionError(f'CSR field mismatch after serialization {file_name}:{ordinal}')
                            data = rebuilt
                            modified_members.add(name)
                            csr_validation[file_name] = {'changed_records': changed_here, 'bytes_before': info.file_size, 'bytes_after': len(data), 'sha256': sha256(data)}
                    release_hashes[name] = sha256(data)
                    output_zip.writestr(info, data)
                manifest = ''.join((f'{release_hashes[name]}  {name}\n' for name in expected_members if name != SUMS_NAME)).encode('utf-8')
                output_zip.writestr(SUMS_NAME, manifest)
                release_hashes[SUMS_NAME] = sha256(manifest)
        with zipfile.ZipFile(TEMP, 'r') as candidate:
            actual_names = candidate.namelist()
            if len(actual_names) != len(set(actual_names)) or set(actual_names) != set(expected_members):
                raise AssertionError('release ZIP member set changed or has duplicates')
            if candidate.testzip() is not None:
                raise AssertionError('release ZIP CRC verification failed')
            manifest_text = candidate.read(SUMS_NAME).decode('utf-8')
            manifest_entries = {}
            for line in manifest_text.splitlines():
                digest, member = line.split('  ', 1)
                manifest_entries[member] = digest
            if set(manifest_entries) != set(actual_names) - {SUMS_NAME}:
                raise AssertionError('SHA256SUMS coverage mismatch')
            for name, expected in manifest_entries.items():
                if sha256(candidate.read(name)) != expected:
                    raise AssertionError(f'SHA256SUMS mismatch: {name}')
        with zipfile.ZipFile(BASE, 'r') as old_zip, zipfile.ZipFile(TEMP, 'r') as new_zip:
            for name in expected_members:
                if name in modified_members or name in (SUMS_NAME, README_NAME):
                    continue
                if old_zip.read(name) != new_zip.read(name):
                    raise AssertionError(f'unexpected resource change: {name}')
        if sum((item['changed_records'] for item in csr_validation.values())) != len(changes):
            raise AssertionError('not every planned text change entered the release')
        TEMP.replace(OUTPUT)
        report = {'release': str(OUTPUT), 'baseline': str(BASE), 'baseline_sha256': b.sha(BASE), 'release_sha256': b.sha(OUTPUT), 'modified_csr_members': sorted(modified_members), 'changed_records': len(changes), 'csr_validation': csr_validation, 'archive_members': len(expected_members), 'zip_crc': 'passed', 'sha256_manifest': 'passed', 'all_non_csr_runtime_resources_unchanged': True, 'translation_bodies_unchanged': True, 'soft_wrap_marker_counts_unchanged': True, 'csr_record_flow': 'passed', 'runtime_tested': False, 'layout_audit': str(WORK / 'build_v4/reflow_final_audit.json')}
        REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(json.dumps(report, ensure_ascii=False, indent=2))
    except Exception:
        if TEMP.exists():
            TEMP.unlink()
        raise
if __name__ == '__main__':
    build()
