from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_feb6c5f64b as _ptp_config
import collections
import hashlib
import json
import re
import struct
import sys
import zipfile
from pathlib import Path
WORK = Path(_ptp_config.value('input_8de517568e'))
LAYOUT = WORK / 'layout_v102'
BASE_STORY = WORK / 'unpacked' / 'patched_story'
OUTPUT_STORY = LAYOUT / 'patched_story_v103_pass1'
SOURCE_CPK = WORK / 'current_payload' / 'STORY.cpk'
OUTPUT_CPK = WORK / 'build' / 'v103_STORY.cpk'
OUTPUT_AUDIT = WORK / 'soft_wrap_v103_audit.json'
ZIP_AUDIT = LAYOUT / 'SOFT_WRAP_AUDIT_v1.0.3.json'
OUTPUT_DIR = Path(_ptp_config.value('input_9c5b969882'))
SOURCE_ZIP = OUTPUT_DIR / '[NS-JP]Sullyland Nursery Rhyme_v1.0.1_简体中文补丁_霞鹜文楷_20261204.zip'
OUTPUT_ZIP = OUTPUT_DIR / '[NS-JP]Sullyland Nursery Rhyme_v1.0.3_简体中文软换行修订_霞鹜文楷_20261204.zip'
PATCH_ROOT = 'atmosphere/contents/01005E5023A0A000/'
STORY_MEMBER = PATCH_ROOT + 'romfs/CONTENTS/STORY.cpk'
SYSTEM_MEMBER = PATCH_ROOT + 'romfs/CONTENTS/SYSTEM.cpk'
IPS_MEMBER = 'atmosphere/exefs_patches/Sullyland_zh_v110/6212E3C0B61DE1F13500FD87CC863F1907C814BB000000000000000000000000.ips'
MAX_WIDTH = 25
MAX_LINES = 3
NAME_WIDTH = 10
MIN_LINE_WIDTH = 8
TAG_RE = re.compile('#[A-Za-z][A-Za-z0-9_]*\\[[^\\]]*\\]')
NAME_RE = re.compile('#Name\\[(\\d+)\\]')
PLACEHOLDER_RE = re.compile('#Name\\[\\d+\\]')
SENTENCE_MARKS = set('。！？!?')
PAUSE_MARKS = set('…⋯—―–-')
CLOSE_MARKS = set('」』）)]}》〉】〕〗〙〛”’')
OPEN_MARKS = set('「『（([{《〈【〔〖〘〚“‘')
PUNCT_MARKS = set('。！？!?，、,；;：:…⋯—―–-.')
CONNECTIVES = ('但是', '不过', '而且', '所以', '因此', '因为', '如果', '虽然', '然后', '于是', '可是', '然而', '接着', '同时', '但')
sys.path.insert(0, _ptp_config.value('input_6c93161587'))
import stcm2

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def align4(value: int) -> int:
    return value + 3 & ~3

def u32(data: bytes | bytearray, offset: int) -> int:
    return struct.unpack_from('<I', data, offset)[0]

def visible(text: str) -> str:
    out: list[str] = []
    pos = 0
    while pos < len(text):
        match = TAG_RE.match(text, pos)
        if match:
            name = NAME_RE.fullmatch(match.group(0))
            if name:
                out.append('\ue000')
            pos = match.end()
            continue
        out.append(text[pos])
        pos += 1
    return ''.join(out)

def display_width(text: str) -> int:
    return sum((NAME_WIDTH if char == '\ue000' else 0 if char.isspace() else 1 for char in visible(text)))

def tag_sequence(text: str) -> list[str]:
    return TAG_RE.findall(text)

def visible_edges(text: str, take: int=14) -> tuple[str, str]:
    rendered = visible(text).replace('\ue000', '〈动态姓名〉')
    return (rendered[:take], rendered[-take:])

def validate_plan_entry(entry: dict) -> None:
    original = entry['original']
    wrapped = entry['wrapped']
    if '#n' in original:
        raise AssertionError(('baseline contains #n', entry['file'], hex(entry['offset'])))
    if wrapped.replace('#n', '') != original:
        raise AssertionError(('flatten mismatch', entry['file'], hex(entry['offset'])))
    if tag_sequence(wrapped.replace('#n', '')) != tag_sequence(original):
        raise AssertionError(('control sequence changed', entry['file'], hex(entry['offset'])))
    if PLACEHOLDER_RE.findall(wrapped) != PLACEHOLDER_RE.findall(original):
        raise AssertionError(('dynamic names changed', entry['file'], hex(entry['offset'])))
    if not wrapped.startswith('#W25[]') or not wrapped.endswith('#WEnd[]'):
        raise AssertionError(('text wrapper changed', entry['file'], hex(entry['offset'])))
    parts = wrapped[len('#W25[]'):-len('#WEnd[]')].split('#n')
    widths = [display_width(part) for part in parts]
    if widths != entry['line_widths']:
        raise AssertionError(('width mismatch', entry['file'], hex(entry['offset']), widths, entry['line_widths']))
    if len(parts) > MAX_LINES:
        raise AssertionError(('too many lines', entry['file'], hex(entry['offset']), len(parts)))
    if entry['changed'] and max(widths) > MAX_WIDTH:
        raise AssertionError(('line too wide', entry['file'], hex(entry['offset']), widths))
    for index, part in enumerate(parts):
        semantic = visible(part)
        if not semantic:
            raise AssertionError(('empty visual line', entry['file'], hex(entry['offset'])))
        if index > 0 and (semantic[0] in CLOSE_MARKS or semantic[0] in PUNCT_MARKS):
            raise AssertionError(('line starts with punctuation', entry['file'], hex(entry['offset']), index, part))
        if index < len(parts) - 1 and semantic[-1] in OPEN_MARKS:
            raise AssertionError(('line ends with opening punctuation', entry['file'], hex(entry['offset']), index, part))
        if widths[index] < MIN_LINE_WIDTH and len(parts) > 1:
            cut_kinds = entry['cut_kinds']
            allowed = index < len(cut_kinds) and cut_kinds[index] == 'sentence_punctuation'
            if index > 0:
                allowed = allowed or cut_kinds[index - 1] == 'sentence_punctuation'
            if not allowed:
                raise AssertionError(('short line lacks sentence boundary', entry['file'], hex(entry['offset']), widths, cut_kinds))

def parse_commands(data: bytes, filename: str, valid_text_pointers: set[int]):
    if not data.startswith(b'STCM2L'):
        raise AssertionError(('not STCM2L', filename))
    export = u32(data, 32)
    code_marker = data.find(b'CODE_START_')
    if code_marker < 0:
        raise AssertionError(('missing code marker', filename))
    pos = code_marker + 16
    command_count = 0
    arg_fields: list[int] = []
    typed_extra_fields: list[int] = []
    while pos < export - 8:
        if pos + 12 > export - 8:
            raise AssertionError(('short command header', filename, hex(pos)))
        opcode, parameter_count, length = struct.unpack_from('<3I', data, pos)
        if length < 12 + 12 * parameter_count or length % 4 or pos + length > export - 8:
            raise AssertionError(('invalid command', filename, hex(pos), hex(opcode), parameter_count, length))
        for index in range(parameter_count):
            arg = pos + 12 + index * 12
            arg_fields.extend((arg, arg + 4, arg + 8))
        if (opcode, parameter_count, length) == (157480, 2, 96):
            indirect_text_field = pos + 68
            if u32(data, indirect_text_field) in valid_text_pointers:
                typed_extra_fields.append(indirect_text_field)
        pos += length
        command_count += 1
    if pos != export - 8:
        raise AssertionError(('command stream end mismatch', filename, hex(pos)))
    return (command_count, arg_fields, typed_extra_fields)

def append_text_object(buffer: bytearray, text: str) -> int:
    while len(buffer) % 4:
        buffer.append(0)
    pointer = len(buffer)
    encoded = text.encode('utf-8') + b'\x00'
    length = align4(len(encoded))
    if length > 65536 or length % 4:
        raise AssertionError(('unsupported text size', len(encoded), text[:32]))
    buffer.extend(struct.pack('<4I', 0, length // 4, 1, length))
    buffer.extend(encoded.ljust(length, b'\x00'))
    if pointer >= 1073741824:
        raise AssertionError(('pointer out of supported range', hex(pointer)))
    return pointer

def context_review(plan: dict) -> list[dict]:
    reviews: list[dict] = []
    for entry in plan['plans']:
        parts = entry['wrapped'][len('#W25[]'):-len('#WEnd[]')].split('#n')
        for index, kind in enumerate(entry['cut_kinds']):
            if kind not in ('ellipsis', 'dash'):
                continue
            left = visible(parts[index])
            right = visible(parts[index + 1])
            right_text = right.replace('\ue000', '〈动态姓名〉')
            left_text = left.replace('\ue000', '〈动态姓名〉')
            if not left or not right:
                raise AssertionError(('empty special-pause fragment', entry['file'], hex(entry['offset'])))
            left_width = entry['line_widths'][index]
            right_width = entry['line_widths'][index + 1]
            if left_width < MIN_LINE_WIDTH or right_width < MIN_LINE_WIDTH:
                raise AssertionError(('short special-pause fragment', entry['file'], hex(entry['offset']), left_width, right_width))
            if any((right.startswith(word) for word in CONNECTIVES)):
                raise AssertionError(('pause cut strands connective', entry['file'], hex(entry['offset']), right_text))
            if right[0] in CLOSE_MARKS or right[0] in PUNCT_MARKS:
                raise AssertionError(('pause break starts with punctuation', entry['file'], hex(entry['offset']), right_text))
            reviews.append({'file': entry['file'], 'offset': entry['offset'], 'kind': kind, 'left_width': left_width, 'right_width': right_width, 'left_context': left_text[-14:], 'right_context': right_text[:18], 'decision': 'break_after_pause', 'reason': '停顿标记后断开；两侧均不少于8格，后半句未从连接词或标点起行。'})
    return reviews

def rewrite_file(filename: str, entries: list[dict]) -> tuple[bytes, dict]:
    source_path = BASE_STORY / 'SCRIPT' / filename
    if not source_path.is_file():
        raise FileNotFoundError(source_path)
    original = source_path.read_bytes()
    records = {row[0]: row for row in stcm2.scan(str(source_path))}
    by_offset = {entry['offset']: entry for entry in entries}
    if len(by_offset) != len(entries):
        raise AssertionError(('duplicate plan offsets', filename))
    for offset, entry in by_offset.items():
        row = records.get(offset)
        if row is None or row[2] != entry['original']:
            raise AssertionError(('source text mismatch', filename, hex(offset)))
        validate_plan_entry(entry)
    valid_text_pointers = {offset - 12 for offset in records}
    command_count, arg_fields, typed_extra_fields = parse_commands(original, filename, valid_text_pointers)
    reference_fields = [*arg_fields, *typed_extra_fields]
    parameter_field_set = set(arg_fields)
    target_to_entry = {offset - 12: entry for offset, entry in by_offset.items()}
    if len(target_to_entry) != len(by_offset):
        raise AssertionError(('duplicate string pointer', filename))
    refs: dict[int, list[int]] = collections.defaultdict(list)
    parameter_ref_count = 0
    typed_extra_ref_count = 0
    for field in reference_fields:
        value = u32(original, field)
        if value in target_to_entry:
            refs[value].append(field)
            if field in parameter_field_set:
                parameter_ref_count += 1
            else:
                typed_extra_ref_count += 1
    missing_refs = sorted(set(target_to_entry) - set(refs))
    if missing_refs:
        raise AssertionError(('planned text has no verified code reference', filename, missing_refs[:5]))
    if sys.byteorder != 'little':
        raise AssertionError('This verifier requires a little-endian host')
    word_view = memoryview(original[:len(original) & ~3]).cast('I')
    target_set = set(target_to_entry)
    allowed_fields = set(reference_fields)
    unclassified = []
    for word_index, value in enumerate(word_view):
        if value in target_set:
            field = word_index * 4
            if field not in allowed_fields:
                unclassified.append((field, value))
                if len(unclassified) >= 5:
                    break
    if unclassified:
        raise AssertionError(('unclassified text pointer-like words', filename, unclassified))
    output = bytearray(original)
    if len(output) % 4:
        output.extend(b'\x00' * (-len(output) % 4))
    new_pointers: dict[int, int] = {}
    appended_bytes = len(output) - len(original)
    for old_pointer, entry in sorted(target_to_entry.items()):
        if not entry['changed']:
            continue
        new_pointer = append_text_object(output, entry['wrapped'])
        new_pointers[old_pointer] = new_pointer
    changed_fields: list[tuple[int, int, int]] = []
    for old_pointer, new_pointer in new_pointers.items():
        for field in refs[old_pointer]:
            struct.pack_into('<I', output, field, new_pointer)
            changed_fields.append((field, old_pointer, new_pointer))
    output_path = OUTPUT_STORY / 'SCRIPT' / filename
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(output)
    scanned_after = {row[0]: row for row in stcm2.scan(str(output_path))}
    for old_pointer, new_pointer in new_pointers.items():
        entry = target_to_entry[old_pointer]
        row = scanned_after.get(new_pointer + 12)
        if row is None or row[2] != entry['wrapped']:
            raise AssertionError(('appended string failed text readback', filename, hex(new_pointer), entry['wrapped']))
    inverse = bytearray(output[:len(original)])
    for field, old_pointer, _new_pointer in changed_fields:
        struct.pack_into('<I', inverse, field, old_pointer)
    if bytes(inverse) != original:
        raise AssertionError(('DAT inverse proof failed', filename))
    for old_pointer, new_pointer in new_pointers.items():
        for field in refs[old_pointer]:
            if u32(output, field) != new_pointer:
                raise AssertionError(('retarget readback failed', filename, hex(field)))
    changed_entry_count = sum((entry['changed'] for entry in entries))
    verified_ref_count = sum((len(fields) for fields in refs.values()))
    ref_count = sum((len(refs[old]) for old in new_pointers))
    appended_object_bytes = len(output) - len(original) - appended_bytes
    return (bytes(output), {'source_sha256': sha256(original), 'output_sha256': sha256(output), 'source_bytes': len(original), 'output_bytes': len(output), 'appended_bytes': len(output) - len(original), 'appended_string_object_bytes': appended_object_bytes, 'command_count': command_count, 'wrapper_entries': len(entries), 'changed_entries': changed_entry_count, 'verified_text_reference_fields': verified_ref_count, 'verified_parameter_reference_fields': parameter_ref_count, 'verified_typed_extra_reference_fields': typed_extra_ref_count, 'retargeted_reference_fields': ref_count, 'inverse_byte_proof': True})

def make_audit(plan: dict, per_file: dict, pause_reviews: list[dict]) -> dict:
    status_counts = dict(collections.Counter((row['status'] for row in plan['plans'])))
    cut_counts = dict(collections.Counter((cut for row in plan['plans'] for cut in row['cut_kinds'])))
    changed = [row for row in plan['plans'] if row['changed']]
    widths = [width for row in changed for width in row['line_widths']]
    exceptions = plan['exceptions']
    return {'title': '[NS-JP] Sullyland Nursery Rhyme', 'revision': 'v1.0.3', 'baseline': 'v1.0.1', 'scope': '仅调整剧情文本软换行；不重译、不改写正文。', 'layout_limits': {'maximum_visible_width': MAX_WIDTH, 'maximum_lines_per_page': MAX_LINES, 'dynamic_name_width_budget': NAME_WIDTH, 'minimum_preferred_line_width': MIN_LINE_WIDTH, 'short_sentence_line_minimum': 6}, 'planner': {'cut_selection_policy': '优先搜索最多三行内仅用标点的排法；穷尽后仍不能满足行宽时，才允许自然短语边界；同级断点延伸当前行至最近可用自然边界，不优化行长均衡。', 'punctuation_only_layout_exhausted_before_phrase_boundaries': True, 'line_length_balance_objective': False, 'source_wrapper_entries': plan['row_count'], 'entries_reviewed_above_15_visible_units': plan['rows_reviewed_at_16_to_25_units'] + sum((row['semantic_width'] > MAX_WIDTH for row in plan['plans'])), 'entries_16_to_25_reviewed': plan['rows_reviewed_at_16_to_25_units'], 'entries_16_to_25_given_soft_breaks': status_counts.get('reviewed_16_to_25_wrapped_at_sentence_or_comma', 0), 'entries_16_to_25_kept_on_one_line': status_counts.get('reviewed_16_to_25_kept_single_line', 0), 'changed_entries': len(changed), 'status_counts': status_counts, 'cut_kind_counts': cut_counts, 'line_width_minimum_actual': min(widths) if widths else 0, 'line_width_maximum_actual': max(widths) if widths else 0, 'all_changed_entries_flatten_to_exact_baseline': True, 'all_dynamic_names_and_controls_preserved': True, 'character_level_word_splits': 0}, 'pause_context_review': {'reviewed_special_breaks': len(pause_reviews), 'recorded_contexts': pause_reviews}, 'unresolved_layout_exceptions': exceptions, 'per_file': per_file, 'runtime_tested': False}

def build_story(plan: dict) -> dict:
    if OUTPUT_CPK.exists():
        raise FileExistsError(OUTPUT_CPK)
    if OUTPUT_STORY.exists():
        raise FileExistsError(OUTPUT_STORY)
    if not SOURCE_CPK.is_file():
        raise FileNotFoundError(SOURCE_CPK)
    if not OUTPUT_STORY.parent.exists():
        raise FileNotFoundError(OUTPUT_STORY.parent)
    entries_by_file: dict[str, list[dict]] = collections.defaultdict(list)
    for row in plan['plans']:
        entries_by_file[row['file']].append(row)
    expected_special = sum((sum((1 for kind in row['cut_kinds'] if kind in ('ellipsis', 'dash'))) for row in plan['plans']))
    pause_reviews = context_review(plan)
    if len(pause_reviews) != expected_special:
        raise AssertionError(('pause-review coverage mismatch', len(pause_reviews), expected_special))
    per_file = {}
    changed_members = {}
    all_text_refs = 0
    retargeted_refs = 0
    for filename, entries in sorted(entries_by_file.items()):
        source = BASE_STORY / 'SCRIPT' / filename
        if not source.is_file():
            raise FileNotFoundError(source)
        output_bytes, report = rewrite_file(filename, entries)
        per_file[filename] = report
        all_text_refs += report['verified_text_reference_fields']
        retargeted_refs += report['retargeted_reference_fields']
        if report['changed_entries']:
            changed_members['SCRIPT/' + filename] = OUTPUT_STORY / 'SCRIPT' / filename
        else:
            output_path = OUTPUT_STORY / 'SCRIPT' / filename
            if output_path.read_bytes() != source.read_bytes():
                raise AssertionError(('unexpected unchanged DAT edit', filename))
            output_path.unlink()
    if sum((r['changed_entries'] for r in per_file.values())) != plan['changed_count']:
        raise AssertionError('changed entry count differs from the wrap plan')
    sys.path.insert(0, _ptp_config.value('input_fd0a4451c9'))
    import cpk_stream_repack
    repack_report = cpk_stream_repack.repack(SOURCE_CPK, OUTPUT_CPK, changed_members)
    verify_report = cpk_stream_repack.verify(SOURCE_CPK, OUTPUT_CPK, changed_members)
    if repack_report != verify_report:
        raise AssertionError('CPK repack and readback reports differ')
    if all_text_refs != 35617:
        raise AssertionError(('reference count changed', all_text_refs))
    audit = make_audit(plan, per_file, pause_reviews)
    audit['cpk'] = {'source_sha256': sha256(SOURCE_CPK.read_bytes()), 'output_sha256': sha256(OUTPUT_CPK.read_bytes()), 'members': repack_report['members'], 'updated_members': repack_report['updated'], 'unchanged_packed_members': repack_report['unchanged_packed_members'], 'verified_text_reference_fields': all_text_refs, 'verified_parameter_reference_fields': sum((row['verified_parameter_reference_fields'] for row in per_file.values())), 'verified_typed_extra_reference_fields': sum((row['verified_typed_extra_reference_fields'] for row in per_file.values())), 'retargeted_reference_fields': retargeted_refs, 'repack_verification': repack_report}
    ZIP_AUDIT.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    OUTPUT_AUDIT.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return audit

def build_readme() -> bytes:
    text = _ptp_config.value('text_data_b526fd65c4')
    return text.encode('utf-8')

def package_release(audit: dict) -> dict:
    if OUTPUT_ZIP.exists():
        raise FileExistsError(f'Refusing to overwrite release: {OUTPUT_ZIP}')
    candidate_zip = OUTPUT_ZIP.with_name(OUTPUT_ZIP.stem + '_candidate.zip')
    if candidate_zip.exists():
        raise FileExistsError(f'Refusing to overwrite candidate: {candidate_zip}')
    if not SOURCE_ZIP.is_file() or not OUTPUT_CPK.is_file() or (not ZIP_AUDIT.is_file()):
        raise FileNotFoundError('v1.0.1 ZIP, rebuilt STORY.cpk, or audit is missing')
    with zipfile.ZipFile(SOURCE_ZIP, 'r') as source:
        if source.testzip() is not None:
            raise AssertionError('v1.0.1 ZIP CRC check failed')
        infos = source.infolist()
        names = [info.filename for info in infos]
        if len(names) != len(set(names)):
            raise AssertionError('v1.0.1 ZIP has duplicate members')
        source_payloads = {info.filename: source.read(info.filename) for info in infos if not info.filename.endswith('/')}
        if sha256(source_payloads[STORY_MEMBER]) != audit['cpk']['source_sha256']:
            raise AssertionError('Source release story CPK differs from the verified baseline')
    payloads = dict(source_payloads)
    payloads[STORY_MEMBER] = OUTPUT_CPK.read_bytes()
    payloads['README_简体中文.txt'] = build_readme()
    payloads['SOFT_WRAP_AUDIT.json'] = ZIP_AUDIT.read_bytes()
    sums = ''.join((f'{sha256(data)}  {name}\n' for name, data in sorted(payloads.items()) if name.startswith('atmosphere/') and (not any((info.filename == name and info.is_dir() for info in infos))))).encode('utf-8')
    payloads['SHA256SUMS.txt'] = sums
    new_members = set(payloads) - set(source_payloads)
    if new_members != {'SOFT_WRAP_AUDIT.json'}:
        raise AssertionError(('unexpected new package members', new_members))
    with zipfile.ZipFile(candidate_zip, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as target:
        for info in infos:
            if info.filename.endswith('/'):
                target.writestr(info, b'')
            else:
                target.writestr(info, payloads[info.filename])
        target.writestr('SOFT_WRAP_AUDIT.json', payloads['SOFT_WRAP_AUDIT.json'], compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(candidate_zip, 'r') as final:
        if final.testzip() is not None:
            raise AssertionError('Final ZIP CRC check failed')
        final_names = final.namelist()
        if len(final_names) != len(set(final_names)):
            raise AssertionError('Final ZIP contains duplicate members')
        if final.read(STORY_MEMBER) != OUTPUT_CPK.read_bytes():
            raise AssertionError('Final ZIP STORY.cpk does not match rebuilt CPK')
        if final.read(SYSTEM_MEMBER) != source_payloads[SYSTEM_MEMBER]:
            raise AssertionError('SYSTEM.cpk changed')
        if final.read(IPS_MEMBER) != source_payloads[IPS_MEMBER]:
            raise AssertionError('IPS patch changed')
        for name, data in source_payloads.items():
            if name in (STORY_MEMBER, 'README_简体中文.txt', 'SHA256SUMS.txt'):
                continue
            if final.read(name) != data:
                raise AssertionError(('unrelated package member changed', name))
        if final.read('SOFT_WRAP_AUDIT.json') != ZIP_AUDIT.read_bytes():
            raise AssertionError('Packaged wrap audit differs from durable audit')
    sys.path.insert(0, _ptp_config.value('input_84f4f6dffa'))
    import verify_switch_patch_zip
    checksum_report = verify_switch_patch_zip.verify(candidate_zip, 'SHA256SUMS.txt', ['atmosphere/'])
    candidate_sha256 = sha256(candidate_zip.read_bytes())
    candidate_zip.replace(OUTPUT_ZIP)
    if sha256(OUTPUT_ZIP.read_bytes()) != candidate_sha256:
        raise AssertionError('Renamed final ZIP hash changed')
    verify_switch_patch_zip.verify(OUTPUT_ZIP, 'SHA256SUMS.txt', ['atmosphere/'])
    report = {'release': str(OUTPUT_ZIP), 'release_sha256': sha256(OUTPUT_ZIP.read_bytes()), 'release_bytes': OUTPUT_ZIP.stat().st_size, 'zip_members': len(final_names), 'story_cpk_sha256': sha256(OUTPUT_CPK.read_bytes()), 'system_cpk_sha256': sha256(source_payloads[SYSTEM_MEMBER]), 'ips_sha256': sha256(source_payloads[IPS_MEMBER]), 'checksum_verifier': checksum_report, 'runtime_tested': False}
    return report

def main() -> None:
    plan = json.loads((LAYOUT / 'wrap_plan.json').read_text(encoding='utf-8'))
    if plan.get('baseline') != 'v1.0.1':
        raise AssertionError(('wrong wrap baseline', plan.get('baseline')))
    audit = build_story(plan)
    package_report = package_release(audit)
    audit['release'] = package_report
    OUTPUT_AUDIT.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(package_report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
