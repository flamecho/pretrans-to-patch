from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_0ffdd27a63 as _ptp_config
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path
WORK = Path(_ptp_config.value('input_024f13a2f4'))
sys.path.insert(0, str(WORK))
sys.path.insert(0, str(WORK / 'font_dependencies'))
import build_release as b
from fontTools.ttLib import TTFont
BASE = b.OUTPUT / '[NS-JP]Vinculum Hearts ～アイリス魔法学園～_v1.4.0_简体中文补丁_v1.3_霞鹜晰黑_20261204.zip'
EXPECTED_BASE_SHA = 'c4f18991d80d0a5f0f380d08623b68abe051334e74454f153bdf7338a1fda52f'
REPORT_INPUT = b.DURABLE / '标点与超15字排版复核_v4_20261204.json'
FONT_REPORT = b.DURABLE / '字体预览/标点位置_v4/预览参数_v4.json'
OUTPUT = b.OUTPUT / '[NS-JP]Vinculum Hearts ～アイリス魔法学園～_v1.4.0_简体中文补丁_v1.4_霞鹜晰黑_标点换行优化_20261204.zip'
TEMP = OUTPUT.with_suffix('.partial.zip')
AUDIT = b.DURABLE / '静态排版验收_v1.4_20261204.json'
SUMS = 'SHA256SUMS.txt'
FONT_WEIGHTS = ('L', 'M', 'B', 'EB')
CHANGED_OUTLINES = {'emdash', 'ellipsis', 'uni3001', 'uni3002', 'uniFE10'}

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def record_semantics(record: dict) -> dict:
    return {key: record[key] for key in ('op', 'payload', 'target', 'flag', 'name_id') if key in record}

def label_targets_by_ordinal(records: list[dict], labels: dict) -> dict:
    relative_to_ordinal = {record['relative']: ordinal for ordinal, record in enumerate(records)}
    return {label: relative_to_ordinal[offset] for label, offset in labels.items()}

def validate_font(base_bytes: bytes, candidate_path: Path, expected: dict) -> dict:
    if sha256(base_bytes) != expected['original_package_font_sha256']:
        raise AssertionError(f'unexpected v1.3 font bytes: {candidate_path.name}')
    candidate_bytes = candidate_path.read_bytes()
    if sha256(candidate_bytes) != expected['candidate_font_sha256']:
        raise AssertionError(f'candidate font hash differs from preview: {candidate_path}')
    original = TTFont(io.BytesIO(base_bytes), lazy=False)
    candidate = TTFont(io.BytesIO(candidate_bytes), lazy=False)
    original_cmap = original.getBestCmap()
    candidate_cmap = candidate.getBestCmap()
    original_order = original.getGlyphOrder()
    candidate_order = candidate.getGlyphOrder()
    if original_cmap != candidate_cmap:
        raise AssertionError(f'font cmap changed: {candidate_path.name}')
    if original_order != candidate_order:
        raise AssertionError(f'font glyph order changed: {candidate_path.name}')
    if original['head'].unitsPerEm != candidate['head'].unitsPerEm:
        raise AssertionError(f'font unitsPerEm changed: {candidate_path.name}')
    if original['hmtx'].metrics != candidate['hmtx'].metrics:
        raise AssertionError(f'horizontal metrics changed: {candidate_path.name}')
    changed = []
    old_glyf = original['glyf']
    new_glyf = candidate['glyf']
    for glyph_name in original_order:
        old_glyph = old_glyf[glyph_name]
        new_glyph = new_glyf[glyph_name]
        old_components = [(part.glyphName, part.x, part.y, getattr(part, 'transform', None)) for part in old_glyph.components] if old_glyph.isComposite() else None
        new_components = [(part.glyphName, part.x, part.y, getattr(part, 'transform', None)) for part in new_glyph.components] if new_glyph.isComposite() else None
        old_coordinates = old_glyph.getCoordinates(old_glyf) if not old_glyph.isComposite() else None
        new_coordinates = new_glyph.getCoordinates(new_glyf) if not new_glyph.isComposite() else None
        if old_components != new_components or old_coordinates != new_coordinates:
            changed.append(glyph_name)
    if set(changed) != CHANGED_OUTLINES or len(changed) != len(CHANGED_OUTLINES):
        raise AssertionError(f'unexpected changed font outlines in {candidate_path.name}: {changed}')
    return {'sha256': sha256(candidate_bytes), 'bytes': len(candidate_bytes), 'cmap_equal': True, 'glyph_order_equal': True, 'units_per_em_equal': True, 'all_horizontal_metrics_equal': True, 'changed_outline_count': len(changed), 'changed_outlines': changed}

def main() -> None:
    if not BASE.is_file():
        raise FileNotFoundError(BASE)
    if not REPORT_INPUT.is_file() or not FONT_REPORT.is_file():
        raise FileNotFoundError('layout or final font preview report is missing')
    if OUTPUT.exists() or TEMP.exists():
        raise FileExistsError(OUTPUT if OUTPUT.exists() else TEMP)
    base_hash = b.sha(BASE)
    if base_hash != EXPECTED_BASE_SHA:
        raise AssertionError(f'baseline hash mismatch: {base_hash}')
    layout_report = json.loads(REPORT_INPUT.read_text(encoding='utf-8'))
    font_report = json.loads(FONT_REPORT.read_text(encoding='utf-8'))
    if layout_report['baseline_sha256'] != EXPECTED_BASE_SHA:
        raise AssertionError('layout report does not identify the approved v1.3 baseline')
    changes = {(item['file'], item['ordinal']): item for item in layout_report['candidate_changes']}
    if len(changes) != 19:
        raise AssertionError(f'expected 19 unique wrap changes, got {len(changes)}')
    if layout_report['summary']['changed_records'] != len(changes):
        raise AssertionError('layout report candidate count mismatch')
    README_NAME = None
    with zipfile.ZipFile(BASE, 'r') as source:
        names = [info.filename for info in source.infolist()]
        if len(names) != len(set(names)):
            raise AssertionError('baseline ZIP has duplicate members')
        README_NAME = next((name for name in names if name.startswith('README_')))
        expected_names = set(names)
        changed_csr = {}
        font_audit = {}
        payload_hashes = {}
        modified_members = set()
        try:
            with zipfile.ZipFile(TEMP, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as output:
                for info in source.infolist():
                    name = info.filename
                    if name == SUMS:
                        continue
                    data = source.read(name)
                    if name.startswith(b.CSR_PREFIX) and name.lower().endswith('.csr'):
                        file_name = name.rsplit('/', 1)[-1]
                        records, labels = b.parse_csr(data)
                        b.verify_flow(records)
                        original_label_targets = label_targets_by_ordinal(records, labels)
                        changed_here = 0
                        for ordinal, record in enumerate(records):
                            proposal = changes.get((file_name, ordinal))
                            if proposal is None:
                                continue
                            if 'text' not in record:
                                raise AssertionError(f'proposal is not a text record: {file_name}:{ordinal}')
                            if record['text'] != proposal['before']:
                                raise AssertionError(f'proposal baseline text mismatch: {file_name}:{ordinal}')
                            replacement = proposal['after']
                            if b.clean_text(record['text']) != b.clean_text(replacement):
                                raise AssertionError(f'translation正文 changed: {file_name}:{ordinal}')
                            record['text'] = replacement
                            changed_here += 1
                        if changed_here:
                            rebuilt = b.serialize_csr(data, records, labels)
                            reparsed, reparsed_labels = b.parse_csr(rebuilt)
                            b.verify_flow(reparsed)
                            if len(reparsed) != len(records):
                                raise AssertionError(f'record count changed: {file_name}')
                            if set(reparsed_labels) != set(labels):
                                raise AssertionError(f'label IDs changed: {file_name}')
                            if label_targets_by_ordinal(reparsed, reparsed_labels) != original_label_targets:
                                raise AssertionError(f'labels point to different records: {file_name}')
                            for ordinal, (old, new) in enumerate(zip(records, reparsed)):
                                if old['op'] != new['op']:
                                    raise AssertionError(f'opcode changed: {file_name}:{ordinal}')
                                if record_semantics(old) != record_semantics(new):
                                    raise AssertionError(f'record control semantics changed: {file_name}:{ordinal}')
                                if 'text' in old:
                                    if b.clean_text(old['text']) != b.clean_text(new['text']):
                                        raise AssertionError(f'正文 changed after serialization: {file_name}:{ordinal}')
                                    if (file_name, ordinal) not in changes and old['text'] != new['text']:
                                        raise AssertionError(f'non-target text changed: {file_name}:{ordinal}')
                            data = rebuilt
                            changed_csr[file_name] = {'changed_records': changed_here, 'bytes_before': info.file_size, 'bytes_after': len(data), 'sha256': sha256(data)}
                            modified_members.add(name)
                    if name.startswith('fonts/VinculumSansMN-') and name.endswith('.ttf'):
                        weight = name.rsplit('-', 1)[-1].removesuffix('.ttf')
                        if weight in font_report['release_font_comparison']:
                            candidate = WORK / 'build_v4' / 'candidate-fonts' / f'VinculumSansMN-{weight}-punctuation-v4.ttf'
                            font_audit[weight] = validate_font(data, candidate, font_report['release_font_comparison'][weight])
                            data = candidate.read_bytes()
                            modified_members.add(name)
                    if name == README_NAME:
                        data += _ptp_config.value('text_data_03d5083aee').encode('utf-8')
                        modified_members.add(name)
                    if name == 'FONT_MODIFICATIONS.txt':
                        data += _ptp_config.value('text_data_c665e597ba').encode('utf-8')
                        modified_members.add(name)
                    payload_hashes[name] = sha256(data)
                    output.writestr(info, data)
                if sum((v['changed_records'] for v in changed_csr.values())) != len(changes):
                    raise AssertionError('not all proposed soft-wrap changes were applied')
                if set(font_audit) != set(FONT_WEIGHTS):
                    raise AssertionError(f'font members not all replaced: {set(font_audit)}')
                manifest = ''.join((f'{payload_hashes[name]}  {name}\n' for name in names if name != SUMS)).encode('utf-8')
                output.writestr(SUMS, manifest)
            with zipfile.ZipFile(TEMP, 'r') as candidate:
                actual_names = [info.filename for info in candidate.infolist()]
                if len(actual_names) != len(set(actual_names)):
                    raise AssertionError('release ZIP has duplicate members')
                if set(actual_names) != expected_names:
                    raise AssertionError('release ZIP member set changed')
                if candidate.testzip() is not None:
                    raise AssertionError('release ZIP CRC failure')
                manifest_entries = {}
                for line in candidate.read(SUMS).decode('utf-8').splitlines():
                    digest, member = line.split('  ', 1)
                    manifest_entries[member] = digest
                if set(manifest_entries) != expected_names - {SUMS}:
                    raise AssertionError('SHA256SUMS coverage mismatch')
                for member, expected_hash in manifest_entries.items():
                    if sha256(candidate.read(member)) != expected_hash:
                        raise AssertionError(f'SHA256SUMS mismatch: {member}')
            changed_members = modified_members | {SUMS}
            with zipfile.ZipFile(BASE, 'r') as old, zipfile.ZipFile(TEMP, 'r') as new:
                for name in names:
                    if name in changed_members:
                        continue
                    if old.read(name) != new.read(name):
                        raise AssertionError(f'unexpected member change: {name}')
                actual_changes = {name for name in names if old.read(name) != new.read(name)}
                if actual_changes != changed_members:
                    raise AssertionError(f'unexpected changed-member set: {actual_changes ^ changed_members}')
            OUTPUT.parent.mkdir(parents=True, exist_ok=True)
            TEMP.replace(OUTPUT)
            audit = {'title': 'Vinculum Hearts v1.4 punctuation and soft-wrap revision', 'date': '2026-12-04', 'release': str(OUTPUT), 'baseline': str(BASE), 'baseline_sha256': base_hash, 'release_sha256': b.sha(OUTPUT), 'release_bytes': OUTPUT.stat().st_size, 'changed_soft_wrap_records': len(changes), 'changed_csr_members': changed_csr, 'fonts': font_audit, 'modified_members': sorted(changed_members), 'archive_members': len(expected_names), 'zip_crc': 'passed', 'sha256_manifest': 'passed', 'all_non_target_members_unchanged': True, 'translation_bodies_unchanged': True, 'record_order_and_opcodes_unchanged': True, 'labels_and_branch_targets_unchanged': True, 'runtime_tested': False, 'layout_audit': str(REPORT_INPUT), 'font_preview_audit': str(FONT_REPORT)}
            AUDIT.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            print(json.dumps(audit, ensure_ascii=True, indent=2))
        except Exception:
            if TEMP.exists():
                TEMP.unlink()
            raise
if __name__ == '__main__':
    main()
