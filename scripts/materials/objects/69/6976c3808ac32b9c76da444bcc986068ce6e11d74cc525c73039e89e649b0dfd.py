from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import csv
import hashlib
import importlib.util
import io
import json
import math
import re
import sys
import zipfile
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
ROOT = Path(_ptp_config.value('input_5075931e97'))
WORK = ROOT / _ptp_config.value('input_264a48b969')
GAME = WORK / 'dec' / 'PCSG00367'
SOURCE_CMP_PATH = GAME / 'cmp.psarc'
SOURCE_UPDATE_PATH = WORK / 'dec_update' / 'PCSG00367' / 'patch01.psarc'
SOURCE_CTITLE_PATH = GAME / 'system' / 'ctitle.csv'
PACKAGE_IN = Path(_ptp_config.value('input_3afc132cb4'))
RELEASE_DIR = Path(_ptp_config.value('input_7686523b96'))
RELEASE_STEM = '[PSV-JP]Goes！_v1.02_简体中文补丁_霞鹜文楷_20261202_r4'
MAX_LINE = 31
MAX = (1 << 40) - 1
DISPLAY_TYPES = {1, 11, 13, 14}
MACRO_RE = re.compile('<\\d+>')
TOKEN_RE = re.compile("<\\d+>|……|…+|\\.{2,}|—+|[A-Za-z0-9]+(?:[’'][A-Za-z0-9]+)*|[\\s\\S]")
SENTENCE_END = set('。！？!?')
CLAUSE_END = set('，、；;：:')
PAUSE_END = set('…—–')
CLOSING = set('，。！？!?；;：:、）》】』」〉〕〗〙〛）)]}\'"')
OPENING = set('（([【『「《〈〔〖〘〚“‘')
PARAGRAPH_MARK = 2

def load_goes_module():
    path = ROOT / 'tools' / 'goes_patch.py'
    spec = importlib.util.spec_from_file_location('goes_patch_fix', path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f'cannot load Goes patch helpers: {path}')
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    module.WORK = WORK
    module.GAME = GAME
    return module
G = load_goes_module()

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def parse_map(raw: bytes) -> tuple[dict[str, bytes], dict[str, object]]:
    parsed = G.parse_psarc(raw)
    return ({member.name: member.data for member in parsed['members']}, parsed)

def read_pool_member(members: dict[str, bytes], script_id: str) -> tuple[str, bytes]:
    path = 'script/script.txt' if script_id == 'root' else f'script/script_{script_id}.txt'
    return (path, members[path])

def script_member_name(script_id: str, extension: str) -> str:
    return 'script/script.' + extension if script_id == 'root' else f'script/script_{script_id}.{extension}'

def text_pool(raw: bytes) -> tuple[list[str], bool, str, bool]:
    decoded = raw.decode('utf-16-le', 'strict')
    bom = decoded.startswith('\ufeff')
    if bom:
        decoded = decoded[1:]
    eol = '\r\n' if '\r\n' in decoded else '\n'
    had_trailing_newline = decoded.endswith(('\n', '\r'))
    normalized = decoded.replace('\r\n', '\n').replace('\r', '\n')
    return (normalized.split('\n'), bom, eol, had_trailing_newline)

def encode_pool(raw: bytes, lines: list[str]) -> bytes:
    _, bom, eol, had_trailing_newline = text_pool(raw)
    output = eol.join(lines)
    if had_trailing_newline and (not output or not output.endswith(eol)):
        output += eol
    if bom:
        output = '\ufeff' + output
    return output.encode('utf-16-le')

def parse_marked(text: str) -> tuple[list[list[str]], list[str]]:
    groups: list[list[str]] = []
    separators: list[str] = []
    current_group: list[str] = []
    buffer: list[str] = []
    cursor = 0
    while cursor < len(text):
        if text[cursor] != '\\':
            buffer.append(text[cursor])
            cursor += 1
            continue
        end = cursor + 1
        while end < len(text) and text[end] == '\\':
            end += 1
        run = text[cursor:end]
        current_group.append(''.join(buffer))
        buffer.clear()
        if len(run) == 1:
            cursor = end
            continue
        groups.append(current_group)
        current_group = []
        separators.append(run)
        cursor = end
    current_group.append(''.join(buffer))
    groups.append(current_group)
    return (groups, separators)

def width_token(token: str) -> int:
    return 2 if MACRO_RE.fullmatch(token) else len(token)

def visible_width(text: str) -> int:
    return sum((width_token(token) for token in TOKEN_RE.findall(text)))

def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text)

def punctuation_tier(tokens: list[str], cut: int) -> int:
    left = tokens[cut - 1][-1]
    while left in '」』）》】〕〗〙〛）)]}\'"':
        cut -= 1
        if cut <= 0:
            return 3
        left = tokens[cut - 1][-1]
    if left in SENTENCE_END:
        return 0
    if left in CLAUSE_END:
        return 1
    if left in PAUSE_END:
        return 2
    return 3

def cut_is_valid(tokens: list[str], cut: int) -> bool:
    if cut <= 0 or cut >= len(tokens):
        return True
    left = tokens[cut - 1][-1]
    right = tokens[cut][0]
    if left in OPENING or right in CLOSING:
        return False
    if right.isspace():
        return False
    if left.isascii() and left.isalnum() and right.isascii() and right.isalnum():
        return False
    return True

def partition_tokens(tokens: list[str], line_count: int, expected_widths: list[float]) -> tuple[list[str] | None, list[int]]:
    if not tokens:
        return ([''] * line_count, [])
    widths = [width_token(token) for token in tokens]
    prefix = [0]
    for width in widths:
        prefix.append(prefix[-1] + width)
    total = prefix[-1]
    actual_count = min(line_count, len(tokens))
    expected = expected_widths[:actual_count]
    if len(expected) != actual_count:
        expected = [total / actual_count] * actual_count
    if sum(expected) <= 0:
        expected = [total / actual_count] * actual_count
    scale = total / sum(expected)
    expected = [value * scale for value in expected]

    @lru_cache(maxsize=None)
    def solve(start: int, lines_left: int):
        line_no = actual_count - lines_left
        if lines_left == 1:
            width = prefix[-1] - prefix[start]
            if width <= MAX_LINE:
                error = (width - expected[line_no]) ** 2
                return ((0, 0, error, ()), ())
            return None
        best = None
        max_end = min(len(tokens) - lines_left + 1, start + MAX_LINE)
        for end in range(start + 1, max_end + 1):
            width = prefix[end] - prefix[start]
            if width > MAX_LINE:
                break
            if not cut_is_valid(tokens, end):
                continue
            rest = solve(end, lines_left - 1)
            if rest is None:
                continue
            rest_cost, rest_cuts = rest
            tier = punctuation_tier(tokens, end)
            fallback = 1 if tier == 3 else 0
            error = (width - expected[line_no]) ** 2
            cuts = (end,) + rest_cuts
            candidate = (fallback + rest_cost[0], tier + rest_cost[1], error + rest_cost[2], cuts)
            if best is None or candidate < best[0]:
                best = (candidate, cuts)
        return best
    result = solve(0, actual_count)
    if result is None:
        return (None, [])
    _, cuts = result
    line_tokens: list[list[str]] = []
    start = 0
    for cut in cuts:
        line_tokens.append(tokens[start:cut])
        start = cut
    line_tokens.append(tokens[start:])
    output = [''.join(line) for line in line_tokens]
    if line_count > actual_count:
        output.extend([''] * (line_count - actual_count))
    tiers = [punctuation_tier(tokens, cut) for cut in cuts]
    return (output, tiers)

def split_source_weights(source_group: list[str]) -> list[int]:
    weights = []
    for segment in source_group:
        clean = segment.lstrip(' \u3000\t')
        weights.append(max(1, visible_width(clean)))
    return weights or [1]

def reflow(source: str, target: str) -> tuple[str, dict[str, object]]:
    source_groups, source_paragraphs = parse_marked(source)
    target_groups, target_paragraphs = parse_marked(target)
    if len(source_groups) != len(target_groups):
        raise ValueError(f'source/target paragraph mismatch: {len(source_groups)} != {len(target_groups)}')
    if len(source_paragraphs) != len(target_paragraphs):
        raise ValueError(f'source/target paragraph separator mismatch: {len(source_paragraphs)} != {len(target_paragraphs)}')
    output_groups: list[str] = []
    source_line_count = 0
    target_line_count = 0
    cut_tiers = Counter()
    max_width = 0
    empty_line_count = 0
    overflow_groups = 0
    for group_index, (source_group, target_group) in enumerate(zip(source_groups, target_groups)):
        plain_target = ''.join(target_group)
        desired_lines = max(1, len(source_group))
        source_line_count += desired_lines
        weights = split_source_weights(source_group)
        total = visible_width(plain_target)
        required_lines = max(desired_lines, math.ceil(total / MAX_LINE) if total else 1)
        if required_lines > desired_lines:
            overflow_groups += 1
            expected = [total / required_lines] * required_lines
        else:
            sum_weights = sum(weights)
            expected = [total * weight / sum_weights for weight in weights]
        tokens = tokenize(plain_target)
        lines, tiers = partition_tokens(tokens, required_lines, expected)
        while lines is None and required_lines < max(1, len(tokens)):
            required_lines += 1
            overflow_groups += 1
            expected = [total / required_lines] * required_lines
            lines, tiers = partition_tokens(tokens, required_lines, expected)
        if lines is None:
            lines = [plain_target] + [''] * (required_lines - 1)
            tiers = []
            empty_line_count += required_lines - 1
        output_groups.append('\\'.join(lines))
        target_line_count += len(lines)
        cut_tiers.update({tier: tiers.count(tier) for tier in set(tiers)})
        max_width = max(max_width, *(visible_width(line) for line in lines), 0)
        empty_line_count += sum((1 for line in lines if not line))
    output = output_groups[0]
    for paragraph_index, marker in enumerate(source_paragraphs):
        output += marker + output_groups[paragraph_index + 1]
    result = {'source_visual_lines': source_line_count, 'output_visual_lines': target_line_count, 'overflow_groups': overflow_groups, 'added_visual_lines': max(0, target_line_count - source_line_count), 'max_line_width': max_width, 'empty_lines': empty_line_count, 'cut_tiers': {'sentence': cut_tiers.get(0, 0), 'clause': cut_tiers.get(1, 0), 'pause': cut_tiers.get(2, 0), 'in_sentence_fallback': cut_tiers.get(3, 0)}}
    if target.replace('\\', '') != output.replace('\\', ''):
        raise ValueError('reflow changed flattened translated text')
    if target_line_count < source_line_count:
        raise ValueError('reflow reduced the original Japanese visual line count')
    return (output, result)

def decode_ops(raw: bytes) -> list[tuple[int, int]]:
    if len(raw) % 8:
        raise ValueError(f'script binary size is not divisible by 8: {len(raw)}')
    return [tuple(__import__('struct').unpack_from('<II', raw, offset)) for offset in range(0, len(raw), 8)]

def usage_classes(binary: bytes) -> tuple[set[int], set[int], dict[int, list[int]]]:
    ops = decode_ops(binary)
    visible: set[int] = set()
    internal: set[int] = set()
    visible_ref_offsets: dict[int, list[int]] = defaultdict(list)
    for index, (opcode, argument) in enumerate(ops):
        if opcode != 514:
            continue
        next_op = ops[index + 1] if index + 1 < len(ops) else None
        if next_op is not None and next_op[0] == 65540 and (next_op[1] in DISPLAY_TYPES):
            visible.add(argument)
            visible_ref_offsets[argument].append(index * 8 + 4)
        else:
            internal.add(argument)
    return (visible, internal, visible_ref_offsets)

def update_visible_refs(binary: bytes, alias_map: dict[int, int]) -> tuple[bytes, int]:
    if not alias_map:
        return (binary, 0)
    output = bytearray(binary)
    ops = decode_ops(binary)
    changed = 0
    for index, (opcode, argument) in enumerate(ops):
        if opcode != 514 or argument not in alias_map:
            continue
        next_op = ops[index + 1] if index + 1 < len(ops) else None
        if next_op is not None and next_op[0] == 65540 and (next_op[1] in DISPLAY_TYPES):
            output[index * 8 + 4:index * 8 + 8] = alias_map[argument].to_bytes(4, 'little')
            changed += 1
    return (bytes(output), changed)

def build_pool_variant(raw_target: bytes, source_lines: list[str], translated_by_index: dict[int, tuple[str, dict[str, object]]], alias_indexes: set[int], alias_new_index: dict[int, int]) -> tuple[bytes, dict[str, object]]:
    lines, _, _, _ = text_pool(raw_target)
    for index, translated in translated_by_index.items():
        if index >= len(lines):
            raise ValueError(f'display pool index outside target text: {index} >= {len(lines)}')
        if index in alias_indexes:
            if index >= len(source_lines):
                raise ValueError(f'alias index outside source text: {index}')
            lines[index] = source_lines[index]
            new_index = alias_new_index[index]
            while len(lines) < new_index:
                lines.append('')
            if len(lines) == new_index:
                lines.append(translated[0])
            else:
                if lines[new_index] and lines[new_index] != translated[0]:
                    raise ValueError(f'appended string collision at pool index {new_index}')
                lines[new_index] = translated[0]
        else:
            lines[index] = translated[0]
    for index in alias_indexes:
        if index in translated_by_index:
            continue
        if index >= len(source_lines):
            raise ValueError(f'alias index outside source pool: {index}')
        lines[index] = source_lines[index]
        new_index = alias_new_index[index]
        while len(lines) < new_index:
            lines.append('')
        if len(lines) == new_index:
            lines.append(source_lines[index])
        elif not lines[new_index]:
            lines[new_index] = source_lines[index]
    return (encode_pool(raw_target, lines), {'pool_line_count_before': len(text_pool(raw_target)[0]), 'pool_line_count_after': len(lines), 'duplicated_alias_entries': len(alias_indexes)})

def collect_variant_records(module, source_pool_bytes: dict[str, bytes], update_ids: set[str] | None=None):
    records = module.extract_display_strings(pool_overrides=source_pool_bytes)
    if update_ids is not None:
        records = [record for record in records if str(record['script']) in update_ids]
    return records

def get_script_records(records) -> dict[str, dict[int, tuple[str, str]]]:
    result: dict[str, dict[int, tuple[str, str]]] = defaultdict(dict)
    for record in records:
        script_id = str(record['script'])
        pool_index = int(record['index'])
        raw_source = str(record['raw'])
        cleaned = str(record['source'])
        existing = result[script_id].get(pool_index)
        if existing and existing[0] != raw_source:
            raise ValueError(f'source text differs for shared slot {script_id}:{pool_index}')
        result[script_id][pool_index] = (raw_source, cleaned)
    return result

def raw_text_pool_map(members: dict[str, bytes]) -> dict[str, bytes]:
    return {Path(name).stem.removeprefix('script_') if Path(name).stem != 'script' else 'root': data for name, data in members.items() if re.fullmatch('script/script(?:_\\d+)?\\.txt', name)}

def source_pool_string(pool_bytes: bytes, index: int) -> str:
    lines, _, _, _ = text_pool(pool_bytes)
    if index >= len(lines):
        raise ValueError(f'source text pool index out of range: {index} >= {len(lines)}')
    return lines[index]

def build_text_replacements(main_original: dict[str, bytes], main_target: dict[str, bytes], update_original: dict[str, bytes], update_target: dict[str, bytes]):
    main_source_pools = raw_text_pool_map(main_original)
    update_source_pools = raw_text_pool_map(update_original)
    main_target_pools = raw_text_pool_map(main_target)
    update_target_pools = raw_text_pool_map(update_target)
    update_ids = set(update_source_pools)
    main_records = collect_variant_records(G, main_source_pools)
    update_records = collect_variant_records(G, update_source_pools, update_ids)
    main_record_map = get_script_records(main_records)
    update_record_map = get_script_records(update_records)
    script_ids = set(main_source_pools) | set(update_source_pools)
    main_replacements: dict[str, bytes] = {}
    update_replacements: dict[str, bytes] = {}
    binary_replacements: dict[str, bytes] = {}
    alias_audit = []
    per_record_stats = []
    total_remapped_refs = 0
    total_alias_slots = 0
    total_reflowed_slots = 0
    for script_id in sorted(script_ids, key=lambda value: -1 if value == 'root' else int(value)):
        binary_name = script_member_name(script_id, 'bin')
        source_binary = main_original[binary_name]
        if main_target[binary_name] != source_binary:
            raise ValueError(f'pre-existing patch changed script bytecode unexpectedly: {binary_name}')
        visible_refs, internal_refs, _ = usage_classes(source_binary)
        main_slot_records = main_record_map.get(script_id, {})
        update_slot_records = update_record_map.get(script_id, {})
        main_pool_src_raw = main_source_pools.get(script_id)
        main_pool_dst_raw = main_target_pools.get(script_id)
        update_pool_src_raw = update_source_pools.get(script_id)
        update_pool_dst_raw = update_target_pools.get(script_id)
        if main_pool_src_raw is None or main_pool_dst_raw is None:
            raise ValueError(f'missing main script pool: {script_id}')
        main_src_lines, _, _, _ = text_pool(main_pool_src_raw)
        update_src_lines = text_pool(update_pool_src_raw)[0] if update_pool_src_raw is not None else None
        alias_indexes = {index for index in visible_refs & internal_refs if index in main_slot_records or index in update_slot_records}
        max_pool_len = max(len(text_pool(main_pool_src_raw)[0]), len(text_pool(main_pool_dst_raw)[0]), len(text_pool(update_pool_src_raw)[0]) if update_pool_src_raw is not None else 0, len(text_pool(update_pool_dst_raw)[0]) if update_pool_dst_raw is not None else 0)
        alias_new_index = {old_index: max_pool_len + offset for offset, old_index in enumerate(sorted(alias_indexes))}
        total_alias_slots += len(alias_indexes)

        def make_layouts(slot_records: dict[int, tuple[str, str]], target_pool_raw: bytes, source_pool_raw: bytes, version: str):
            target_lines = text_pool(target_pool_raw)[0]
            source_lines = text_pool(source_pool_raw)[0]
            translated: dict[int, tuple[str, dict[str, object]]] = {}
            for index, (source_raw, _) in slot_records.items():
                if index >= len(target_lines) or index >= len(source_lines):
                    raise ValueError(f'pool index missing in {version}: {script_id}:{index}')
                formatted, stats = reflow(source_raw, target_lines[index])
                translated[index] = (formatted, stats)
                per_record_stats.append({'version': version, 'script': script_id, 'pool_index': index, 'source': source_raw, 'old_target': target_lines[index], 'new_target': formatted, **stats})
            return translated
        main_layouts = make_layouts(main_slot_records, main_pool_dst_raw, main_pool_src_raw, 'base')
        main_replacements[script_member_name(script_id, 'txt')] = build_pool_variant(main_pool_dst_raw, main_src_lines, main_layouts, alias_indexes, alias_new_index)[0]
        total_reflowed_slots += len(main_layouts)
        if update_pool_src_raw is not None and update_pool_dst_raw is not None:
            update_layouts = make_layouts(update_slot_records, update_pool_dst_raw, update_pool_src_raw, 'update')
            _, update_meta = build_pool_variant(update_pool_dst_raw, update_src_lines or [], update_layouts, alias_indexes, alias_new_index)
            update_replacements[script_member_name(script_id, 'txt')] = build_pool_variant(update_pool_dst_raw, update_src_lines or [], update_layouts, alias_indexes, alias_new_index)[0]
            total_reflowed_slots += len(update_layouts)
        else:
            update_layouts = {}
            update_meta = {}
        if alias_indexes:
            for index in sorted(alias_indexes):
                base_text = main_layouts.get(index)
                update_text = update_layouts.get(index)
                old_index_text = main_src_lines[index]
                alias_audit.append({'script': script_id, 'pool_index': index, 'visible_target_index': alias_new_index[index], 'source_internal_key': old_index_text, 'base_display_translation': base_text[0] if base_text else None, 'update_display_translation': update_text[0] if update_text else None, 'visible_reference_count': sum((1 for position in range(0, len(source_binary), 8) if int.from_bytes(source_binary[position:position + 4], 'little') == 514 and int.from_bytes(source_binary[position + 4:position + 8], 'little') == index and (position + 16 <= len(source_binary)) and (int.from_bytes(source_binary[position + 8:position + 12], 'little') == 65540) and (int.from_bytes(source_binary[position + 12:position + 16], 'little') in DISPLAY_TYPES)))})
            changed_binary, remapped_refs = update_visible_refs(source_binary, alias_new_index)
            if changed_binary != source_binary:
                binary_replacements[binary_name] = changed_binary
                total_remapped_refs += remapped_refs
    return (main_replacements, update_replacements, binary_replacements, {'display_pool_slots_reflowed': total_reflowed_slots, 'shared_display_resource_slots_duplicated': total_alias_slots, 'visible_bytecode_references_remapped': total_remapped_refs, 'shared_slot_examples': alias_audit, 'records': per_record_stats})

def rewrite_ctitle(source: bytes, target: bytes):
    source_text = source.decode('utf-16-le', 'strict')
    target_text = target.decode('utf-16-le', 'strict')
    source_bom = source_text.startswith('\ufeff')
    target_bom = target_text.startswith('\ufeff')
    if source_bom:
        source_text = source_text[1:]
    if target_bom:
        target_text = target_text[1:]
    source_eol = '\r\n' if '\r\n' in source_text else '\n'
    target_eol = '\r\n' if '\r\n' in target_text else '\n'
    source_rows = list(csv.reader(io.StringIO(source_text)))
    target_rows = list(csv.reader(io.StringIO(target_text)))
    if len(source_rows) != len(target_rows):
        raise ValueError(f'ctitle row mismatch: {len(source_rows)} != {len(target_rows)}')
    stats = []
    for row_index, (srow, trow) in enumerate(zip(source_rows, target_rows)):
        if len(srow) != len(trow):
            raise ValueError(f'ctitle column mismatch at row {row_index}')
        for col in range(1, min(3, len(srow))):
            formatted, item_stats = reflow(srow[col], trow[col])
            trow[col] = formatted
            stats.append({'row': row_index, 'column': col, **item_stats})
    out = io.StringIO(newline='')
    writer = csv.writer(out, lineterminator=target_eol)
    writer.writerows(target_rows)
    value = out.getvalue()
    if target_bom:
        value = '\ufeff' + value
    return (value.encode('utf-16-le'), stats)

def build_packages():
    if not SOURCE_CMP_PATH.exists() or not SOURCE_UPDATE_PATH.exists():
        raise FileNotFoundError('decrypted base/update PSARC is missing from repair workspace')
    source_cmp_raw = SOURCE_CMP_PATH.read_bytes()
    source_update_raw = SOURCE_UPDATE_PATH.read_bytes()
    source_cmp, source_cmp_meta = parse_map(source_cmp_raw)
    source_update, source_update_meta = parse_map(source_update_raw)
    with zipfile.ZipFile(PACKAGE_IN) as archive:
        bad = archive.testzip()
        if bad:
            raise ValueError(f'input patch ZIP CRC failure: {bad}')
        old_names = set(archive.namelist())
        old_cmp_raw = archive.read('app/PCSG00367/cmp.psarc')
        old_update_raw = archive.read('patch/PCSG00367/patch01.psarc')
        old_cmp, old_cmp_meta = parse_map(old_cmp_raw)
        old_update, old_update_meta = parse_map(old_update_raw)
        old_font = archive.read('app/PCSG00367/font/FOT-AnitoStd-M.otf')
        old_ctitle = archive.read('app/PCSG00367/system/ctitle.csv')
        old_eboot = archive.read('app/PCSG00367/eboot.bin')
        license_names = [name for name in old_names if name.lower().endswith('_ofl.txt')]
        if len(license_names) != 1:
            raise ValueError(f'expected one font OFL license in input patch, found {license_names}')
        font_license = archive.read(license_names[0])
    if set(source_cmp) != set(old_cmp):
        raise ValueError('main cmp.psarc member set differs from the verified source')
    if set(source_update) != set(old_update):
        raise ValueError('update patch01.psarc member set differs from the verified source')
    if not source_cmp_meta['path_md5_valid'] or not old_cmp_meta['path_md5_valid']:
        raise ValueError('cmp.psarc member path hash validation failed')
    if not source_update_meta['path_md5_valid'] or not old_update_meta['path_md5_valid']:
        raise ValueError('patch01.psarc member path hash validation failed')
    changed_cmp_members = {name for name in source_cmp if source_cmp[name] != old_cmp[name]}
    if any((not name.startswith('script/') or not name.endswith('.txt') for name in changed_cmp_members)):
        raise ValueError(f'unexpected pre-existing cmp changes: {sorted(changed_cmp_members)[:20]}')
    for name in source_update:
        if name.startswith('character/') and source_update[name] != old_update[name]:
            raise ValueError(f'existing package altered original character image: {name}')
    if old_ctitle == SOURCE_CTITLE_PATH.read_bytes():
        raise ValueError('input package ctitle is unexpectedly untranslated')
    main_text_replacements, update_text_replacements, bin_replacements, layout_audit = build_text_replacements(source_cmp, old_cmp, source_update, old_update)
    ctitle_rebuilt, ctitle_stats = rewrite_ctitle(SOURCE_CTITLE_PATH.read_bytes(), old_ctitle)
    cmp_replacements = {**main_text_replacements, **bin_replacements}
    new_cmp_raw = G.pack_psarc(old_cmp_raw, cmp_replacements)
    new_update_raw = G.pack_psarc(old_update_raw, update_text_replacements)
    new_cmp, new_cmp_meta = parse_map(new_cmp_raw)
    new_update, new_update_meta = parse_map(new_update_raw)
    expected_cmp = {**old_cmp, **cmp_replacements}
    expected_update = {**old_update, **update_text_replacements}
    if new_cmp != expected_cmp:
        raise ValueError('rebuilt cmp.psarc does not match expected members')
    if new_update != expected_update:
        raise ValueError('rebuilt patch01.psarc does not match expected members')
    if not new_cmp_meta['path_md5_valid'] or not new_update_meta['path_md5_valid']:
        raise ValueError('rebuilt PSARC member path hash validation failed')
    internal_key_checks = 0
    for item in layout_audit['shared_slot_examples']:
        sid = item['script']
        path = script_member_name(sid, 'txt')
        pool = G.decode_script_pool(new_cmp[path])
        idx = item['pool_index']
        src_pool = G.decode_script_pool(source_cmp[path])
        if pool[idx] != src_pool[idx]:
            raise ValueError(f'internal resource key was not restored: {sid}:{idx}')
        new_index = item['visible_target_index']
        if new_index >= len(pool):
            raise ValueError(f'duplicated display pool index missing: {sid}:{new_index}')
        if pool[new_index] != item['base_display_translation']:
            raise ValueError(f'base display copy mismatch: {sid}:{new_index}')
        internal_key_checks += 1
    line_records = layout_audit['records']
    line_summary = {'display_pool_slots_reflowed': layout_audit['display_pool_slots_reflowed'], 'source_soft_break_records': sum((1 for item in line_records if item['source_visual_lines'] > 1)), 'source_visual_lines': sum((item['source_visual_lines'] for item in line_records)), 'output_visual_lines': sum((item['output_visual_lines'] for item in line_records)), 'overflow_records': sum((1 for item in line_records if item['output_visual_lines'] > item['source_visual_lines'])), 'added_visual_lines': sum((item['added_visual_lines'] for item in line_records)), 'max_line_width': max((item['max_line_width'] for item in line_records), default=0), 'punctuation_cuts': dict(Counter((tier for item in line_records for tier, count in item['cut_tiers'].items() for _ in range(count)))), 'internal_resource_keys_restored': internal_key_checks, 'shared_pool_indices_duplicated': layout_audit['shared_display_resource_slots_duplicated'], 'visible_bytecode_references_remapped': layout_audit['visible_bytecode_references_remapped']}
    if line_summary['max_line_width'] > MAX_LINE:
        offenders = [{'script': item['script'], 'pool_index': item['pool_index'], 'source': item['source'], 'target': item['new_target'], 'width': item['max_line_width']} for item in line_records if item['max_line_width'] > MAX_LINE]
        raise ValueError(f"layout exceeds {MAX_LINE} display units: {line_summary['max_line_width']}; samples={json.dumps(offenders[:5], ensure_ascii=False)}")
    changed_update = {name for name in source_update if new_update[name] != source_update[name]}
    changed_update_nontext = [name for name in changed_update if not name.startswith('script/') or not name.endswith('.txt')]
    if changed_update_nontext:
        raise ValueError(f'update reflow changed non-script files: {changed_update_nontext}')
    for name in source_update:
        if name.startswith('character/') and new_update[name] != source_update[name]:
            raise ValueError(f'rebuilt patch changed a GXT sprite: {name}')
    visible_readback = 0
    for sid in raw_text_pool_map(source_cmp):
        binary_name = script_member_name(sid, 'bin')
        old_bin = decode_ops(old_cmp[binary_name])
        new_bin = decode_ops(new_cmp[binary_name])
        if len(old_bin) != len(new_bin):
            raise ValueError(f'opcode count changed for {sid}')
        pool_name = script_member_name(sid, 'txt')
        old_pool = G.decode_script_pool(old_cmp[pool_name])
        new_pool = G.decode_script_pool(new_cmp[pool_name])
        for index, (old_op, new_op) in enumerate(zip(old_bin, new_bin)):
            if old_op[0] != 514 or index + 1 >= len(new_bin):
                continue
            next_op = new_bin[index + 1]
            if next_op[0] != 65540 or next_op[1] not in DISPLAY_TYPES:
                continue
            new_idx = new_op[1]
            old_idx = old_op[1]
            if new_idx >= len(new_pool) or old_idx >= len(old_pool):
                raise ValueError(f'display string index out of range after rebuild: {sid}:{index}')
            if new_pool[new_idx].replace('\\', '') != old_pool[old_idx].replace('\\', ''):
                raise ValueError(f'flattened visible text changed: {sid}:{index}')
            visible_readback += 1
    line_summary['visible_references_readback'] = visible_readback
    source_pkg = WORK / 'game.pkg'
    source_update_pkg = WORK / 'update.pkg'
    source_hashes = {'base_pkg': {'bytes': source_pkg.stat().st_size, 'sha256': G.sha256(source_pkg)}, 'update_pkg': {'bytes': source_update_pkg.stat().st_size, 'sha256': G.sha256(source_update_pkg)}, 'decrypted_base_cmp': {'bytes': len(source_cmp_raw), 'sha256': sha256(source_cmp_raw)}, 'decrypted_update_patch01': {'bytes': len(source_update_raw), 'sha256': sha256(source_update_raw)}, 'preserved_input_eboot': {'bytes': len(old_eboot), 'sha256': sha256(old_eboot)}}
    outputs = {}
    payload_vita3k = {'app/PCSG00367/cmp.psarc': new_cmp_raw, 'app/PCSG00367/eboot.bin': old_eboot, 'app/PCSG00367/font/FOT-AnitoStd-M.otf': old_font, 'app/PCSG00367/system/ctitle.csv': ctitle_rebuilt, 'patch/PCSG00367/patch01.psarc': new_update_raw}
    payload_repatch = {'rePatch/PCSG00367/cmp.psarc': new_cmp_raw, 'rePatch/PCSG00367/font/FOT-AnitoStd-M.otf': old_font, 'rePatch/PCSG00367/system/ctitle.csv': ctitle_rebuilt, 'rePatch/PCSG00367/patch01.psarc': new_update_raw}

    def write_release(suffix: str, payloads: dict[str, bytes], install_method: str):
        release_path = RELEASE_DIR / f'{RELEASE_STEM}_{suffix}.zip'
        if release_path.exists():
            raise FileExistsError(f'refusing to overwrite a release: {release_path}')
        docs = _ptp_config.value('text_mapping_c6a419416f')
        merged = {**payloads, **docs}
        merged['LICENSE_LXGW_WenKai_OFL.txt'] = font_license
        manifest = {'title': 'Goes!', 'version': 'v1.02', 'release_date': '20261202', 'title_id': 'PCSG00367', 'install_method': install_method, 'runtime_tested': False, 'source_artifact': PACKAGE_IN.name, 'source_packages': source_hashes, 'fixes': ['Duplicated shared speaker-name/resource-name pool entries and redirected only visible text references.', 'Preserved Japanese visual line counts when possible and preferred punctuation boundaries.', 'Kept every original GXT asset from the v1.01 update unchanged.'], 'layout': {'max_line_width': MAX_LINE, 'unit': 'visible text units; dynamic <n> macros count as two', **line_summary}, 'files': [{'path': name, 'bytes': len(data), 'sha256': sha256(data)} for name, data in sorted(merged.items())]}
        merged['manifest.json'] = json.dumps(manifest, ensure_ascii=False, indent=2).encode('utf-8') + b'\n'
        with zipfile.ZipFile(release_path, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for name, data in sorted(merged.items()):
                archive.writestr(name, data)
        with zipfile.ZipFile(release_path) as archive:
            if archive.testzip():
                raise ValueError(f'release CRC failure: {release_path}')
            names = archive.namelist()
            if len(names) != len(set(names)):
                raise ValueError(f'duplicate package paths: {release_path}')
            packaged_manifest = json.loads(archive.read('manifest.json').decode('utf-8'))
            declared = {entry['path']: entry for entry in packaged_manifest['files']}
            if set(declared) != set(names) - {'manifest.json'}:
                raise ValueError(f'manifest coverage mismatch: {release_path}')
            for name, entry in declared.items():
                data = archive.read(name)
                if len(data) != entry['bytes'] or sha256(data) != entry['sha256']:
                    raise ValueError(f'release payload hash mismatch: {release_path}:{name}')
            for name, expected in payloads.items():
                if archive.read(name) != expected:
                    raise ValueError(f'payload round trip mismatch: {release_path}:{name}')
        result = {'path': str(release_path), 'bytes': release_path.stat().st_size, 'sha256': G.sha256(release_path), 'files': len(merged)}
        return result
    outputs['vita3k'] = write_release('Vita3K覆盖版', payload_vita3k, 'Vita3K app/patch 覆盖包')
    outputs['repatch'] = write_release('PSV原生rePatch版', payload_repatch, 'PS Vita 原生 rePatch 覆盖包')
    audit = {'artifact': PACKAGE_IN.name, 'output': outputs, 'source': source_hashes, 'source_cmp_member_count': len(source_cmp), 'source_update_member_count': len(source_update), 'cmp_changed_members': sorted(set(cmp_replacements)), 'update_changed_members': sorted(update_text_replacements), 'line_layout': line_summary, 'sprite_key_fix': {'shared_pool_slots_duplicated': layout_audit['shared_display_resource_slots_duplicated'], 'visible_opcode_refs_remapped': layout_audit['visible_bytecode_references_remapped'], 'internal_resource_keys_verified': internal_key_checks, 'examples': layout_audit['shared_slot_examples']}, 'runtime_tested': False}
    audit_path = WORK / 'repair_acceptance_20261202.json'
    audit_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(audit, ensure_ascii=False, indent=2)[:12000])
if __name__ == '__main__':
    build_packages()
