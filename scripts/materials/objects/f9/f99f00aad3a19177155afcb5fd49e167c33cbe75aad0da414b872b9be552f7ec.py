from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import argparse
import csv
import hashlib
import io
import json
import re
import struct
import sys
import zipfile
from collections import Counter
from pathlib import Path
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK.parent / 'tools'))
from goes_patch import parse_psarc
RELEASE_DIR = Path(_ptp_config.value('input_fcd11b4a29'))
STEM = '[PSV-JP]Goes！_v1.02_简体中文补丁_霞鹜文楷_20261202'
FONT = 'font/FOT-AnitoStd-M.otf'
CTITLE = 'system/ctitle.csv'
LICENSE = 'LICENSE_LXGW_WenKai_OFL.txt'
DOCS = {LICENSE, 'README_安装说明.txt', 'static-verification.json', 'manifest.json'}
PLATFORMS = {'PSV原生rePatch版': ('rePatch/PCSG00367/', 'rePatch/PCSG00367/', False), 'Vita3K覆盖版': ('app/PCSG00367/', 'patch/PCSG00367/', True)}
R4_HASHES = {'PSV原生rePatch版': 'dfdfe5070450f4eeb71c65f89b10ec0969c7dc4b7bc6fe4a9b6fbab2107c4fab', 'Vita3K覆盖版': '0cf8b77ea33caf6b821579f4490e5d87122ea0c504cf53ce05942b01aa93557f'}
MAX_LINE = 31
DISPLAY_TYPES = {1, 11, 13, 14}
POOL_NAME = re.compile('script/script(?:_\\d+)?\\.txt\\Z')
PAGE_SEPARATOR = re.compile('(\\\\{2,})')
MACRO = re.compile('<\\d+>')
TOKEN = re.compile("<\\d+>|……|…+|\\.{2,}|—+|[A-Za-z0-9]+(?:[’'][A-Za-z0-9]+)*|[\\s\\S]")
OPENING = set('（([【『「《〈〔〖〘〚“‘')
CLOSING = set('，。！？!?；;：:、）》】』」〉〕〗〙〛）)]}\'"')
QUOTE_CLOSERS = '」』）》】〕〗〙〛）)]}\'"'
PUNCTUATION_TIERS = {**dict.fromkeys('。！？!?', 'sentence'), **dict.fromkeys('，、；;：:', 'clause'), **dict.fromkeys('…—–', 'pause')}
IN_SENTENCE = 'in_sentence'

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def read_release(directory: Path, revision: str, platform: str):
    path = directory / f'{STEM}_{revision}_{platform}.zip'
    raw = path.read_bytes()
    digest = sha256(raw)
    if revision == 'r4' and digest != R4_HASHES[platform]:
        raise ValueError(f'r4 ZIP differs from verified baseline: {path}')
    app, update, include_eboot = PLATFORMS[platform]
    members = {'cmp': app + 'cmp.psarc', 'update': update + 'patch01.psarc', 'ctitle': app + CTITLE, 'font': app + FONT, 'font_license': LICENSE}
    if include_eboot:
        members['eboot'] = app + 'eboot.bin'
    expected = set(members.values()) | DOCS
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or set(names) != expected:
            raise ValueError(f'unexpected, unsafe or duplicate archive members: {path}')
        bad = archive.testzip()
        if bad:
            raise ValueError(f'CRC failed in {path}: {bad}')
        manifest = json.loads(archive.read('manifest.json'))
        metadata = json.loads(archive.read('static-verification.json'))
        if manifest.get('title_id') != 'PCSG00367' or metadata.get('title_id') != 'PCSG00367':
            raise ValueError(f'incorrect title ID in {path}')
        if manifest.get('runtime_tested') is not False or metadata.get('runtime_tested') is not False:
            raise ValueError(f'incorrect runtime test status in {path}')
        if metadata.get('release') != path.name:
            raise ValueError(f'static metadata identifies a different package: {path}')
        manifest_files = manifest['files']
        declared = {entry['path']: entry for entry in manifest_files}
        if len(declared) != len(manifest_files) or set(declared) != expected - {'manifest.json'}:
            raise ValueError(f'manifest coverage failed in {path}')
        for name, entry in declared.items():
            data = archive.read(name)
            if len(data) != entry['bytes'] or sha256(data) != entry['sha256']:
                raise ValueError(f'manifest hash or length mismatch in {path}: {name}')
        payload = {key: archive.read(member) for key, member in members.items()}
    return (payload, {'path': str(path.resolve()), 'bytes': len(raw), 'sha256': digest, 'member_count': len(names)})

def archive_members(raw: bytes, context: str) -> dict[str, bytes]:
    parsed = parse_psarc(raw)
    incoming = parsed['members']
    members = {member.name: member.data for member in incoming}
    if not parsed['path_md5_valid'] or len(members) != len(incoming):
        raise ValueError(f'invalid PSARC paths: {context}')
    return members

def decode_text(raw: bytes) -> tuple[str, bool]:
    text = raw.decode('utf-16-le', 'strict')
    return (text.removeprefix('\ufeff'), text.startswith('\ufeff'))

def split_pool(raw: bytes) -> tuple[list[str], tuple[str, ...], bool]:
    text, bom = decode_text(raw)
    parts = re.split('(\\r\\n|\\r|\\n)', text)
    return (parts[::2], tuple(parts[1::2]), bom)

def groups(value: str) -> tuple[list[list[str]], list[str]]:
    parts = PAGE_SEPARATOR.split(value)
    return ([page.split('\\') for page in parts[::2]], parts[1::2])

def visible_width(text: str) -> int:
    return sum((2 if MACRO.fullmatch(token) else len(token) for token in TOKEN.findall(text)))

def cut_tiers(lines: list[str]) -> Counter:
    return Counter((PUNCTUATION_TIERS.get(left.rstrip(QUOTE_CLOSERS)[-1:], IN_SENTENCE) for left, right in zip(lines, lines[1:]) if left and right))

def verify_new_cuts(lines: list[str], context: str):
    plain = ''.join(lines)
    token_ends = {match.end() for match in TOKEN.finditer(plain)}
    quotes = [match.start() for match in re.finditer('"', plain)]
    opening_quotes = set(quotes[:len(quotes) // 2 * 2:2])
    offset = 0
    for left, right in zip(lines, lines[1:]):
        offset += len(left)
        if not left or not right:
            raise ValueError(f'updated layout has a blank line: {context}')
        if offset not in token_ends:
            raise ValueError(f'updated layout splits a protected token: {context}')
        if left[-1] in OPENING or offset - 1 in opening_quotes or (right[0] in CLOSING and offset not in opening_quotes) or (right[0] in '”’…—–～~━') or right[0].isspace():
            raise ValueError(f'updated layout violates line opening/closing rules: {context}')

def verify_soft_lines(source: str, old: str, new: str, context: str, stats: dict):
    source_groups, source_pages = groups(source)
    old_groups, old_pages = groups(old)
    new_groups, new_pages = groups(new)
    if old_pages != new_pages or source_pages != old_pages:
        raise ValueError(f'hard page separators changed: {context}')
    stats['fields_checked'] += 1
    stats['fields_changed'] += old != new
    for page, (source_lines, old_lines, new_lines) in enumerate(zip(source_groups, old_groups, new_groups)):
        where = f'{context}, page {page + 1}'
        plain = ''.join(old_lines)
        if plain != ''.join(new_lines):
            raise ValueError(f'translated text or controls changed: {where}')
        widths = [visible_width(line) for line in new_lines]
        if max(widths) > MAX_LINE:
            raise ValueError(f'line wider than {MAX_LINE} units: {where}')
        if len(new_lines) != len(old_lines) or len(new_lines) < len(source_lines):
            raise ValueError(f'visual line count changed: {where}')
        if len(new_lines) > len(source_lines) and sum(widths) <= len(source_lines) * MAX_LINE:
            raise ValueError(f'unnecessary added visual line: {where}')
        old_cuts = cut_tiers(old_lines)
        new_cuts = cut_tiers(new_lines)
        if old_lines != new_lines:
            if len(source_lines) == 1:
                raise ValueError(f'modified a group without a Japanese soft break: {where}')
            if not old_cuts[IN_SENTENCE]:
                raise ValueError(f'modified a group without a prior sentence-internal cut: {where}')
            if new_cuts[IN_SENTENCE] > old_cuts[IN_SENTENCE]:
                raise ValueError(f'introduced an extra sentence-internal cut: {where}')
            verify_new_cuts(new_lines, where)
            stats['groups_changed'] += 1
        stats['source_visual_lines'] += len(source_lines)
        stats['output_visual_lines'] += len(new_lines)
        stats['max_line_width'] = max(stats['max_line_width'], max(widths))
        stats['r4_cuts'].update(old_cuts)
        stats['r5_cuts'].update(new_cuts)

def layout_stats() -> dict:
    return {'fields_checked': 0, 'fields_changed': 0, 'groups_changed': 0, 'source_visual_lines': 0, 'output_visual_lines': 0, 'max_line_width': 0, 'r4_cuts': Counter(dict.fromkeys((*dict.fromkeys(PUNCTUATION_TIERS.values()), IN_SENTENCE), 0)), 'r5_cuts': Counter(dict.fromkeys((*dict.fromkeys(PUNCTUATION_TIERS.values()), IN_SENTENCE), 0))}

def references(source_raw: bytes, r4_raw: bytes, context: str):
    original_ops = list(struct.iter_unpack('<II', source_raw))
    r4_ops = list(struct.iter_unpack('<II', r4_raw))
    if len(original_ops) != len(r4_ops):
        raise ValueError(f'r4 bytecode changed instruction count: {context}')
    visible = {}
    internal = set()
    visible_refs = alias_refs = 0
    for index, (original_op, r4_op) in enumerate(zip(original_ops, r4_ops)):
        opcode, argument = original_op
        following = original_ops[index + 1] if index + 1 < len(original_ops) else (0, 0)
        is_visible = opcode == 514 and following[0] == 65540 and (following[1] in DISPLAY_TYPES)
        if not is_visible:
            if original_op != r4_op:
                raise ValueError(f'r4 changed non-display bytecode: {context}:{index}')
            if opcode == 514:
                internal.add(argument)
            continue
        current_opcode, current_slot = r4_op
        if current_opcode != opcode or visible.get(current_slot, argument) != argument:
            raise ValueError(f'ambiguous source slot for display string: {context}:{index}')
        visible[current_slot] = argument
        visible_refs += 1
        alias_refs += argument != current_slot
    if any((new != old and (old not in internal or new in internal) for new, old in visible.items())):
        raise ValueError(f'r4 redirects a slot outside the expected shared-key repair: {context}')
    return (visible, internal, visible_refs, alias_refs)

def verify_script_layout(source, baseline, rebuilt, source_code, r4_code, context: str) -> dict:
    if set(source) != set(baseline) or set(baseline) != set(rebuilt):
        raise ValueError(f'PSARC member inventory changed: {context}')
    changed = sorted((name for name in baseline if baseline[name] != rebuilt[name]))
    if any((not POOL_NAME.fullmatch(name) for name in changed)):
        raise ValueError(f'updated resource outside display string pools: {context}: {changed}')
    stats = layout_stats()
    stats.update(script_pools_checked=0, visible_references=0, internal_strings_checked=0, retained_speaker_display_slots=0, retained_speaker_display_references=0, changed_pool_members=changed)
    for name in baseline:
        if not POOL_NAME.fullmatch(name):
            continue
        binary_name = name.removesuffix('.txt') + '.bin'
        key = f'{context}:{name}'
        original_lines, _, _ = split_pool(source[name])
        before, eol, bom = split_pool(baseline[name])
        after, new_eol, new_bom = split_pool(rebuilt[name])
        if eol != new_eol or bom != new_bom or len(before) != len(after):
            raise ValueError(f'pool record or encoding changed: {key}')
        display, internal, visible_refs, alias_refs = references(source_code[binary_name], r4_code[binary_name], key)
        modified = {i for i, (a, b) in enumerate(zip(before, after)) if a != b}
        if modified - display.keys() or modified & internal:
            raise ValueError(f'edited a non-display or resource-lookup slot: {key}')
        for index in internal:
            if after[index] != original_lines[index]:
                raise ValueError(f'Japanese resource lookup key differs from original: {key}:{index}')
        for target_index, source_index in display.items():
            verify_soft_lines(original_lines[source_index], before[target_index], after[target_index], f'{key}:{source_index}->{target_index}', stats)
        stats['script_pools_checked'] += 1
        stats['visible_references'] += visible_refs
        stats['internal_strings_checked'] += len(internal)
        stats['retained_speaker_display_slots'] += sum((a != b for a, b in display.items()))
        stats['retained_speaker_display_references'] += alias_refs
    return stats

def verify_ctitle(source: bytes, baseline: bytes, rebuilt: bytes) -> dict:
    source_text, _ = decode_text(source)
    old_text, bom = decode_text(baseline)
    new_text, new_bom = decode_text(rebuilt)
    if bom != new_bom or re.findall('\\r\\n|\\r|\\n', old_text) != re.findall('\\r\\n|\\r|\\n', new_text):
        raise ValueError('ctitle CSV encoding or line endings changed')
    original_rows, before_rows, after_rows = (list(csv.reader(io.StringIO(text))) for text in (source_text, old_text, new_text))
    if len(original_rows) != len(before_rows) or len(before_rows) != len(after_rows):
        raise ValueError('ctitle CSV row count changed')
    stats = layout_stats()
    for row_index, (source_row, old_row, new_row) in enumerate(zip(original_rows, before_rows, after_rows)):
        if len(source_row) != len(old_row) or len(old_row) != len(new_row):
            raise ValueError(f'ctitle CSV column count changed: {row_index}')
        for column, (a, b, c) in enumerate(zip(source_row, old_row, new_row)):
            if column in {1, 2}:
                verify_soft_lines(a, b, c, f'ctitle:{row_index}:{column}', stats)
            elif b != c:
                raise ValueError(f'changed non-display column: ctitle:{row_index}:{column}')
    return stats

def verify(release_dir: Path, baseline_dir: Path) -> dict:
    original_base = WORK / 'dec' / 'PCSG00367'
    original_update = WORK / 'dec_update' / 'PCSG00367' / 'patch01.psarc'
    base_source = archive_members((original_base / 'cmp.psarc').read_bytes(), 'original base')
    update_source = archive_members(original_update.read_bytes(), 'original update')
    editions = []
    hashes = []
    for platform in PLATFORMS:
        before, old_zip = read_release(baseline_dir, 'r4', platform)
        after, new_zip = read_release(release_dir, 'r5', platform)
        for key in before.keys() - {'cmp', 'update', 'ctitle'}:
            if before[key] != after[key]:
                raise ValueError(f'unrelated payload changed: {platform}:{key}')
        editions.append((before, after))
        hashes.append({'platform': platform, 'verified_r4': old_zip, 'verified_r5': new_zip})
    (before_psv, after_psv), (before_vita3k, after_vita3k) = editions
    for key in before_psv:
        if before_psv[key] != before_vita3k[key] or after_psv[key] != after_vita3k[key]:
            raise ValueError(f'shared payload differs by platform: {key}')
    base_before = archive_members(before_psv['cmp'], 'r4 base')
    base_after = archive_members(after_psv['cmp'], 'r5 base')
    update_before = archive_members(before_psv['update'], 'r4 update')
    update_after = archive_members(after_psv['update'], 'r5 update')
    for name in ('system/chara.csv', 'system/image.csv'):
        if base_after[name] != base_source[name]:
            raise ValueError(f'character lookup table differs from original: {name}')
    sprite_names = sorted((name for name in update_source if name.startswith('character/') and name.endswith('.gxt')))
    if len(sprite_names) != 5 or any((update_after[name] != update_source[name] for name in sprite_names)):
        raise ValueError('r5 did not retain all five original update portraits')
    base = verify_script_layout(base_source, base_before, base_after, base_source, base_before, 'base')
    overlay = verify_script_layout(update_source, update_before, update_after, base_source, base_before, 'update')
    chapter = verify_ctitle((original_base / CTITLE).read_bytes(), before_psv['ctitle'], after_psv['ctitle'])
    if not any((part['fields_changed'] for part in (base, overlay, chapter))):
        raise ValueError('no sentence-internal layout was updated')
    return {'runtime_tested': False, 'zip_crc_and_manifest': 'passed', 'equivalent_shared_payloads_across_platforms': True, 'source_character_gxts_verified': sprite_names, 'releases': hashes, 'base_layout': base, 'update_layout': overlay, 'chapter_layout': chapter}

def main():
    parser = argparse.ArgumentParser(description='Compare the two r5 Goes! patches with r4 and the Japanese original.')
    parser.add_argument('--release-dir', type=Path, default=RELEASE_DIR, help='directory with both r5 archives')
    parser.add_argument('--baseline-dir', type=Path, default=RELEASE_DIR, help='directory with both verified r4 archives')
    parser.add_argument('--audit', type=Path, default=WORK / 'repair_acceptance_20261202_r5.json')
    args = parser.parse_args()
    audit = verify(args.release_dir, args.baseline_dir)
    report = json.dumps(audit, ensure_ascii=False, indent=2) + '\n'
    args.audit.write_text(report, encoding='utf-8')
    sys.stdout.reconfigure(encoding='utf-8')
    print(report, end='')
if __name__ == '__main__':
    main()
