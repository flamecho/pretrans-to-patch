from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_0ffdd27a63 as _ptp_config
import collections
import gc
import hashlib
import io
import json
import re
import sys
import zipfile
from pathlib import Path, PurePosixPath
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_v5_release as release
import embedded_fonts as fonts
from finalize_wraps import LEDGER
b = release.b
FINAL_REPORT = b.DURABLE / '静态排版与内嵌字库验收_v1.5_20261204.json'
REVIEWED_CLAUSE_EXCEPTIONS = _ptp_config.value('reviewed_clause_exceptions_b38c7968fc')

def digest(blob):
    return hashlib.sha256(blob).hexdigest()

def stable_controls(record):
    return {key: record[key] for key in ('op', 'payload', 'target', 'flag', 'name_id') if key in record}

def target_rows(records, labels):
    indices = {rec['relative']: ordinal for ordinal, rec in enumerate(records)}
    return {label: indices[offset] for label, offset in labels.items()}

def width_table(font_bytes):
    font = b.TTFont(io.BytesIO(font_bytes))
    cmap = font.getBestCmap()
    metrics = font['hmtx'].metrics
    upem = font['head'].unitsPerEm
    return {chr(cp): metrics[name][0] * 32.0 / upem for cp, name in cmap.items()}

def measure(text, widths):
    visible = re.sub('\\{\\{.*?\\}\\}', '名', text)
    visible = re.sub('</?[^>]+>', '', visible)
    return sum((widths[ch] for ch in visible))

def main():
    package = release.OUTPUT if release.OUTPUT.exists() else release.TEMP
    assert package.is_file()
    assert b.sha(release.a.BASE) == release.a.EXPECTED_SHA
    ledger = json.loads(LEDGER.read_text(encoding='utf-8'))
    plan = {(row['file'], row['ordinal']): row for row in ledger['changes']}
    built = json.loads(release.BUILD_REPORT.read_text(encoding='utf-8'))
    expected_changed = set(built['changed_members'])
    parsed_files = []
    bundle_reports = []
    observed_changes = []
    actual_modified_members = []
    total_texts = 0
    explicit_pages = 0
    over15 = 0
    nonexplicit_pages = 0
    tier_counts = collections.Counter()
    retained_phrases = []
    reviewed_clause_exceptions = []
    max_width = 0.0
    max_rows = 0
    baseline_markers = 0
    release_markers = 0
    with zipfile.ZipFile(release.a.BASE) as original, zipfile.ZipFile(package) as final:
        names = final.namelist()
        assert len(names) == len(set(names)), 'duplicate ZIP member'
        assert set(names) == set(original.namelist()), 'member set changed'
        for name in names:
            path = PurePosixPath(name)
            assert name and (not path.is_absolute()) and ('\\' not in name)
            assert all((part not in {'', '.', '..'} for part in name.split('/')))
        assert final.testzip() is None, 'CRC failure'
        entries = {}
        for line in final.read(release.SUMS).decode('utf-8').splitlines():
            match = re.fullmatch('([0-9a-f]{64})  (.+)', line)
            assert match, line
            expected, member = match.groups()
            assert member not in entries
            entries[member] = expected
        assert set(entries) == set(names) - {release.SUMS}
        for member, expected in entries.items():
            assert digest(final.read(member)) == expected, member
        print('ZIP integrity and all payload hashes passed', flush=True)
        for weight, font_bytes in fonts.FONT_BLOBS.items():
            assert final.read(f'fonts/VinculumSansMN-{weight}.ttf') == font_bytes
        widths = width_table(final.read('fonts/VinculumSansMN-M.ttf'))
        japanese = {path.name: path for path in b.japanese_csr_files()}
        for name in names:
            old = original.read(name)
            new = final.read(name)
            if old != new:
                actual_modified_members.append(name)
            if name.startswith(b.CSR_PREFIX) and name.endswith('.CSR'):
                filename = name.rsplit('/', 1)[-1]
                source, source_labels = b.parse_csr(japanese[filename].read_bytes())
                before, before_labels = b.parse_csr(old)
                after, after_labels = b.parse_csr(new)
                before_flow = b.verify_flow(before)
                after_flow = b.verify_flow(after)
                assert before_flow == after_flow
                assert len(source) == len(before) == len(after)
                assert target_rows(before, before_labels) == target_rows(after, after_labels)
                assert target_rows(source, source_labels) == target_rows(after, after_labels)
                choices = 0
                changed_here = []
                for ordinal, (jp, left, right) in enumerate(zip(source, before, after)):
                    key = (filename, ordinal)
                    assert stable_controls(left) == stable_controls(right), key
                    if 'text' not in left:
                        assert old[left['offset']:left['end']] == new[right['offset']:right['end']], key
                        continue
                    total_texts += 1
                    current = right['text']
                    expected = plan[key]['after'] if key in plan else left['text']
                    assert current == expected, key
                    if key in plan:
                        assert left['text'] == plan[key]['before'], key
                    assert b.clean_text(left['text']) == b.clean_text(current), key
                    assert b.PROTECTED_RE.findall(b.clean_text(left['text'])) == b.PROTECTED_RE.findall(b.clean_text(current)), key
                    if left['text'] != current:
                        observed_changes.append(key)
                        changed_here.append(ordinal)
                    elif 'text' in left:
                        assert old[left['offset']:left['end']] == new[right['offset']:right['end']], key
                    if right['op'] in ([4, 16], [4, 17]):
                        choices += 1
                        assert left['text'] == current, key
                    assert not any((ord(ch) < 32 and ch != '\x01' for ch in current))
                    visible = re.sub('\\{\\{.*?\\}\\}', '名', b.clean_text(current))
                    visible = re.sub('</?[^>]+>', '', visible)
                    over15 += len(visible) > 15
                    raw_lines = current.split('\x01')
                    measured = [measure(line, widths) for line in raw_lines]
                    max_width = max(max_width, *measured)
                    max_rows = max(max_rows, len(raw_lines))
                    assert max(measured, default=0) <= 850.01, (key, measured)
                    assert len(raw_lines) <= 3, (key, len(raw_lines))
                    baseline_markers += left['text'].count('\x01')
                    release_markers += current.count('\x01')
                    if '\x01' not in jp['text']:
                        nonexplicit_pages += 1
                        assert left['text'] == current, key
                        continue
                    explicit_pages += 1
                    content_lines = b.source_lines(current)
                    for line in content_lines[1:]:
                        assert line.strip(), key
                        assert line.lstrip()[0] not in b.CLOSE_PUNCTUATION | {'—', '―'}, (key, line)
                    for line in content_lines[:-1]:
                        assert line.rstrip()[-1] not in b.OPEN_PUNCTUATION, (key, line)
                    flat = b.clean_text(current)
                    offsets = release.a.current_cut_positions(current)
                    tiers = [release.a.cut_tier(flat, pos) for pos in offsets]
                    for index, tier in enumerate(tiers):
                        if tier is None:
                            assert key in REVIEWED_CLAUSE_EXCEPTIONS, (key, tiers)
                            left, right, reason = REVIEWED_CLAUSE_EXCEPTIONS[key]
                            assert content_lines[index] == left and content_lines[index + 1] == right, key
                            tiers[index] = (3, 'reviewed_clause_boundary')
                            reviewed_clause_exceptions.append({'file': filename, 'ordinal': ordinal, 'left': left, 'right': right, 'reason': reason})
                    for tier in tiers:
                        tier_counts[tier[1]] += 1
                    if any((tier[1] in {'phrase', 'reviewed_clause_boundary'} for tier in tiers)):
                        retained_phrases.append({'file': filename, 'ordinal': ordinal, 'text': current})
                parsed_files.append({'file': filename, 'records': len(after), 'labels': len(after_labels), 'flow': after_flow, 'unchanged_choice_records': choices, 'changed_records': len(changed_here), 'bytes_before': len(old), 'bytes_after': len(new)})
            elif name.startswith(b.PREFAB_PREFIX) and name.endswith('.jp'):
                print('Verifying packaged runtime fonts:', name.rsplit('/', 1)[-1], flush=True)
                bundle_reports.append(fonts.verify_font_bundle(old, new, name))
                gc.collect()
            elif name not in {release.SUMS, 'README_安装与说明.txt', 'FONT_MODIFICATIONS.txt'}:
                assert old == new, f'unauthorized payload change: {name}'
        assert set(actual_modified_members) == expected_changed
        assert set(observed_changes) == set(plan) and len(observed_changes) == len(plan)
        assert len(parsed_files) == 26
        assert len(bundle_reports) == 10
        assert sum((len(row['font_objects']) for row in bundle_reports)) == 40
        screenshot = next((row for row in ledger['changes'] if row['file'] == 'adv000.CSR' and row['ordinal'] == 45))
        assert screenshot['after'] == '很抱歉，那件事请容我拒绝。\x01\u3000那么告辞'
    report = {'release': str(release.OUTPUT), 'checked_archive': str(package), 'release_sha256': b.sha(package), 'bytes': package.stat().st_size, 'baseline': str(release.a.BASE), 'baseline_sha256': release.a.EXPECTED_SHA, 'archive_members': len(names), 'hashed_payloads': len(entries), 'zip_crc': 'passed', 'safe_and_unique_paths': 'passed', 'sha256_manifest': 'passed', 'changed_records': len(plan), 'csr_files_checked': len(parsed_files), 'all_text_records_checked': total_texts, 'source_explicit_pages': explicit_pages, 'pages_over_15_evaluated': over15, 'source_nonexplicit_pages_unchanged': nonexplicit_pages, 'flattened_translation_bodies_unchanged': True, 'control_codes_dynamic_tokens_branches_choices_page_boundaries_unchanged': True, 'nontext_record_bytes_unchanged': True, 'all_non_target_text_record_bytes_unchanged': True, 'soft_wrap_markers_before': baseline_markers, 'soft_wrap_markers_after': release_markers, 'width_limit_px': 850, 'max_measured_line_width_px': max_width, 'font_size_px': 32, 'max_lines': max_rows, 'measurement_name_substitution': 'privacy placeholder macro measured as one representative fullwidth glyph; user-custom names may occupy more width', 'boundary_tier_counts': dict(tier_counts), 'width_forced_or_source_chant_phrase_pages': retained_phrases, 'reviewed_clause_boundary_exceptions': reviewed_clause_exceptions, 'balance_objective_used': False, 'leading_punctuation_violations': 0, 'font_bundles_checked': len(bundle_reports), 'embedded_font_objects_checked': 40, 'all_embedded_fonts_match_approved_candidate_bytes': True, 'external_fonts_match_embedded_fonts': True, 'all_other_font_fields_and_nonfont_objects_unchanged': True, 'csr_validation': parsed_files, 'font_validation': bundle_reports, 'actual_modified_members': actual_modified_members, 'all_other_payloads_baseline_identical': True, 'ledger': str(LEDGER), 'runtime_tested': False}
    b.save(FINAL_REPORT, report)
    if package == release.TEMP:
        assert not release.OUTPUT.exists()
        package.replace(release.OUTPUT)
        assert b.sha(release.OUTPUT) == report['release_sha256']
        report['checked_archive'] = str(release.OUTPUT)
        report['published_after_complete_static_readback'] = True
        b.save(FINAL_REPORT, report)
    b.log(f"v1.5交付完成：{release.OUTPUT}；SHA-256 {report['release_sha256']}。最终ZIP的{len(entries)}个载荷全部校验通过，26份CSR中{total_texts}条文本逐条回读，应用{len(plan)}{_ptp_config.value('text_data_655e009a57')}")
    print(json.dumps({key: report[key] for key in ('release', 'release_sha256', 'bytes', 'changed_records', 'all_text_records_checked', 'font_bundles_checked', 'embedded_font_objects_checked', 'runtime_tested')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
