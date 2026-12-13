"""Build the title's structured native archives and reopen every member.

All inputs are immutable originals plus versioned reviewed proposals. Binary
members without JSON (notably config/name and config/dummy) are retained and
their decompressed bytes are checked separately from semantic JSON equality.
"""
from __future__ import annotations
import _ptp_source_config_764740c6c9 as _ptp_config
import argparse
import copy
import hashlib
import json
import re
import shutil
import subprocess
from collections import Counter
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
TOOLS = Path(_ptp_config.value('input_9180d0a070'))
PATH_TOKEN = re.compile('([^.\\[\\]]+)|\\[(\\d+)\\]')

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(4 << 20), b''):
            h.update(block)
    return h.hexdigest()

def write(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def path_parts(path):
    if path.startswith('$.'):
        path = path[2:]
    tokens = []
    cursor = 0
    for match in PATH_TOKEN.finditer(path):
        gap = path[cursor:match.start()]
        if gap not in ('', '.'):
            raise ValueError(f'Unsupported proposal selector: {path!r}')
        tokens.append(int(match[2]) if match[2] is not None else match[1])
        cursor = match.end()
    if cursor != len(path) or not tokens:
        raise ValueError(f'Invalid proposal selector: {path!r}')
    return tokens

def resolve(document, path):
    parent = document
    for token in path[:-1]:
        parent = parent[token]
    return (parent, path[-1])

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('kind', choices=['config', 'scenario'])
    parser.add_argument('--output-root', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--dictionary', type=Path, default=AUDIT / 'dictionary_definition_layout_review_20261204_r2.json')
    parser.add_argument('--story', type=Path, default=AUDIT / 'story_soft_wrap_plan_20261204_r6.json')
    parser.add_argument('--replay', type=Path, default=AUDIT / 'replay_translation_proposals_wrapreviewed_20261204_r4.json')
    parser.add_argument('--outlines', type=Path)
    parser.add_argument('--nameplates', type=Path)
    parser.add_argument('--choice-audit', type=Path, default=AUDIT / 'choice_ui_geometry_readonly_20261204.json')
    parser.add_argument('--raw-override', type=Path, help='Validated exact raw-member replacement receipt')
    args = parser.parse_args()
    kind, root = (args.kind, args.output_root.resolve())
    if root.exists() or args.report.exists():
        raise FileExistsError('Preserve existing versioned outputs/reports')
    if WORK.resolve() not in root.parents:
        raise ValueError("Build output must remain in this title's workspace")
    if kind == 'scenario' and (args.outlines is None or args.nameplates is None):
        raise ValueError('Scenario builds require frozen outline and nameplate proposals')
    original_dir, pack, readback = (root / x for x in ('original', 'pack', 'readback'))
    original_dir.mkdir(parents=True)
    pack.mkdir()
    readback.mkdir()
    eboot = (WORK / 'source/PSP_GAME/SYSDIR/EBOOT.BIN.dec').read_bytes()
    keys = {m[1].decode('ascii') for m in re.finditer(b'ULJM\\d{5}\\x00{1,4}([A-Za-z0-9]{13})\\x00{1,4}', eboot)}
    if len(keys) != 1:
        raise ValueError("Expected the title's one unique archive-key marker")
    key = keys.pop()

    def run(arguments, cwd, log):
        result = subprocess.run([str(x) for x in arguments], cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace')
        (root / log).write_text((result.stdout + result.stderr).replace(key, '[redacted]'), encoding='utf-8')
        if result.returncode:
            raise RuntimeError(f'Native archive operation failed ({result.returncode}); see {root / log}')
    source_info, source_body = (WORK / 'plain' / f'{kind}_{x}' for x in ('info.psb.m', 'body.bin'))
    source_hashes = {str(x): sha(x) for x in (source_info, source_body)}
    for file in (source_info, source_body):
        shutil.copy2(file, original_dir / file.name)
    run([TOOLS / 'PsbDecompile.exe', 'info-psb', '-k', key, '-l', '131', '-a', '-o', original_dir, source_info.name], original_dir, 'source_extract.log')
    index_path = original_dir / f'{kind}_info.psb.m.json'
    index = read(index_path)
    suffixes = index['expire_suffix_list']
    if len(suffixes) != 1:
        raise ValueError('Unexpected member suffix declaration')
    suffix = suffixes[0]
    members_dir = original_dir / kind
    original_documents, original_binary = ({}, {})
    for name in index['file_info']:
        native = members_dir / f'{name}{suffix}'
        json_path = native.with_name(native.name + '.json')
        if json_path.exists():
            original_documents[name] = read(json_path)
            mirror = WORK / 'plain' / f'{kind}_psb' / f'{name}.json'
            if not mirror.exists() or read(mirror) != original_documents[name]:
                raise ValueError(f'Original extraction and reviewed source differ: {name}')
        else:
            if not native.exists():
                raise FileNotFoundError(native)
            original_binary[name] = {'bytes': native.stat().st_size, 'sha256': sha(native)}
    documents = copy.deepcopy(original_documents)
    changes, assigned, inputs = ([], set(), {})
    internal_map_choices_preserved = []

    def load_input(path):
        path = Path(path)
        inputs[str(path)] = sha(path)
        return read(path)

    def apply(name, tokens, source, target, surface, provenance):
        identity = (name, tuple(tokens))
        if identity in assigned:
            raise ValueError(f'Duplicate/overlapping field proposal: {identity}')
        assigned.add(identity)
        if name not in documents:
            raise ValueError(f'Proposal targets missing/nonstructured native member: {name}')
        parent, token = resolve(documents[name], tokens)
        if parent[token] != source:
            raise ValueError(f'Source assertion failed for {name} {tokens!r}')
        if not isinstance(target, str):
            raise TypeError('Translated visible fields must be strings')
        parent[token] = target
        changes.append({'member': name, 'path': tokens, 'surface': surface, 'source': source, 'target': target, 'changed': target != source, 'provenance': provenance})

    def apply_location(location, source, target, surface, provenance):
        prefix, path = location.split(':', 1)
        expected = kind + '/'
        if not prefix.startswith(expected) or not prefix.endswith('.json'):
            raise ValueError(f'Unexpected location for {kind}: {location}')
        name = prefix[len(expected):-5]
        apply(name, path_parts(path), source, target, surface, provenance)
    aux_path = AUDIT / 'aux_translation_proposals.json'
    aux = load_input(aux_path)
    term_review = load_input(AUDIT / 'dictionary_final_semantic_geometry_review_20261204.json')
    approved_terms = {x['location']: x for x in term_review['semantic_reviews']}
    pronunciation = {x['index']: x for x in term_review['additional_multi_reading_character_risks'] if x['status'] == 'PROPOSE_CORRECTION'}
    reading_corrections = []
    for item in aux['items']:
        if not item['location'].startswith(kind + '/'):
            continue
        target = item['target']
        if item.get('review_required'):
            decision = approved_terms.get(item['location'])
            if decision is None or decision['recommended_term'] != target or (not decision['can_clear_term_review_flag_after_parent_review']):
                raise ValueError(f"Unreviewed auxiliary translation: {item['location']}")
        if item['surface'] == 'dictionary_reading':
            i = int(re.search('data\\[(\\d+)\\]', item['location'])[1])
            if i in pronunciation:
                correction = pronunciation[i]
                if target != correction['reading']:
                    raise ValueError('Pronunciation correction baseline drift')
                target = correction['proposed_reading']
                reading_corrections.append({'location': item['location'], 'before': item['target'], 'after': target, 'reason': correction['note']})
        apply_location(item['location'], item['source'], target, item['surface'], str(aux_path))
    if kind == 'config':
        system_path = AUDIT / 'system_prompt_translation_proposals.json'
        for item in load_input(system_path)['items']:
            apply('text', [item['key']], item['source'], item['target'], 'system_prompt', str(system_path))
        for item in load_input(args.replay)['items']:
            apply_location(item['location'], item['source'], item['target'], item['surface'], str(args.replay))
        dictionary = load_input(args.dictionary)
        if dictionary['static_candidate_count'] != 319 or dictionary['unresolved_count']:
            raise ValueError('Dictionary semantic review is incomplete')
        for item in dictionary['items']:
            if ''.join(item['content_lines']) != item['body_baseline']:
                raise ValueError('Dictionary frozen wording changed')
            apply_location(item['location'] + '.data', item['source'], item['target'], 'dictionary_entry', str(args.dictionary))
    else:
        titles_path = AUDIT / 'scene_title_translation_proposals.json'
        title_proposals = load_input(titles_path)
        titles = {}
        for item in title_proposals['items']:
            if item['source'] in titles and titles[item['source']] != item['target']:
                raise ValueError('Ambiguous mirrored scene title')
            titles[item['source']] = item['target']
            for occurrence in item['locations']:
                apply_location(occurrence['location'], item['source'], item['target'], 'scene_list_title', str(titles_path))
        title_mirrors = 0
        for name, document in documents.items():
            if not name.endswith('.txt'):
                continue
            for i, scene in enumerate(document.get('scenes', [])):
                source = scene['title']
                if source not in titles:
                    raise ValueError(f'Untranslated per-scene title mirror: {name}/{i}')
                apply(name, ['scenes', i, 'title'], source, titles[source], 'scene_record_title_mirror', str(titles_path))
                title_mirrors += 1
        if title_mirrors != 1283:
            raise ValueError('Scene title mirror inventory drift')
        story = load_input(args.story)
        load_input(args.choice_audit)
        if story['review_queue_count']:
            raise ValueError('Story layout queue is not complete')
        scene_lookup = {}
        for name, doc in documents.items():
            if isinstance(doc, dict) and isinstance(doc.get('scenes'), list):
                for i, scene in enumerate(doc['scenes']):
                    identity = (name, scene['label'])
                    if identity in scene_lookup:
                        raise ValueError('Ambiguous scene label')
                    scene_lookup[identity] = i
        for item in story['items']:
            match = re.fullmatch('([^:]+):(.+):(texts|selects)\\[(\\d+)\\]', item['location'])
            if not match:
                raise ValueError('Unsupported story stable selector')
            name, label, field, i = (match[1], match[2], match[3], int(match[4]))
            path = ['scenes', scene_lookup[name, label], field, i, 2 if field == 'texts' else 'text']
            scene = documents[name]['scenes'][scene_lookup[name, label]]
            if field == 'selects' and str(scene.get('selectInfo', {}).get('type', '')).startswith('map'):
                if scene['selects'][i]['text'] != item['source']:
                    raise ValueError('Original internal map key changed')
                internal_map_choices_preserved.append({'location': item['location'], 'member': name, 'path': path, 'original_internal_key': item['source'], 'unapplied_translation_candidate': item['target'], 'select_type': scene['selectInfo']['type'], 'reason': 'Native MapSelectDialog uses text as posNameMap lookup; labels are images excluded by user, and reachable map flow disables/clears selection history.'})
                continue
            if item['target'].replace('\n', '') != item['target_baseline']:
                raise ValueError('Frozen story wording drift')
            apply(name, path, item['source'], item['target'], 'story_' + field, str(args.story))
        if len(internal_map_choices_preserved) != 337 or sum((x['surface'] == 'story_selects' for x in changes)) != 264:
            raise ValueError('Native text-choice/map-key classification inventory changed')
        for file, surface in [(args.outlines, 'outline'), (args.nameplates, 'nameplate_display')]:
            proposal = load_input(file)
            if proposal.get('status') != 'PASS' or proposal.get('unresolved_count', 0):
                raise ValueError(f'Incomplete visible-surface proposals: {surface}')
            for item in proposal['items']:
                apply(item['member'], item['path'], item['source'], item['target'], surface, str(file))
    reverse = copy.deepcopy(documents)
    for item in reversed(changes):
        parent, token = resolve(reverse[item['member']], item['path'])
        if parent[token] != item['target']:
            raise ValueError('Overlapping resource edits')
        parent[token] = item['source']
    if reverse != original_documents:
        raise ValueError('Unrelated structured data changed outside the explicit ledger')
    raw_overrides = {}
    if args.raw_override:
        if kind != 'config':
            raise ValueError('This title only has an audited raw config/name override')
        receipt = load_input(args.raw_override)
        name = receipt.get('member')
        if receipt.get('status') != 'PASS' or name != 'name' or name not in original_binary:
            raise ValueError('Raw override is not the audited keyboard label')
        if receipt.get('original_and_target_objects_differ_only_at') != 'root[54][0]':
            raise ValueError('Raw keyboard semantic diff proof is missing')
        replacement = Path(receipt['target']).resolve(strict=True)
        expected_source = original_binary[name]
        if receipt['source_sha256'] != expected_source['sha256']:
            raise ValueError('Raw keyboard source hash differs')
        if not replacement.stat().st_size == expected_source['bytes'] == receipt['bytes']:
            raise ValueError('Raw keyboard fixed length differs')
        if sha(replacement) != receipt['target_sha256']:
            raise ValueError('Raw keyboard target hash differs')
        old_data = (members_dir / f'{name}{suffix}').read_bytes()
        new_data = replacement.read_bytes()
        if old_data[:10937] != new_data[:10937] or old_data[10940:] != new_data[10940:] or old_data[10937:10940] != '記'.encode('utf-8') or (new_data[10937:10940] != '符'.encode('utf-8')):
            raise ValueError('Raw keyboard change is not the exact approved three-byte label')
        raw_overrides[name] = {'path': replacement, 'receipt': str(args.raw_override), 'source': expected_source, 'target': {'bytes': len(new_data), 'sha256': sha(replacement)}}
    shutil.copytree(members_dir, pack / kind)
    for name, override in raw_overrides.items():
        shutil.copy2(override['path'], pack / kind / f'{name}{suffix}')
    for file in original_dir.iterdir():
        if file.is_file():
            shutil.copy2(file, pack / file.name)
    for name, document in documents.items():
        native = pack / kind / f'{name}{suffix}'
        write(native, document)
        write(native.with_name(native.name + '.json'), document)
    write(root / 'field_change_ledger.json', {'kind': kind, 'inputs': inputs, 'items': changes, 'reading_corrections_separate_from_layout': reading_corrections, 'internal_map_choice_keys_preserved': internal_map_choices_preserved})
    write(root / 'checkpoint.json', {'status': 'EXPECTED_DOCUMENTS_FROZEN', 'fields': len(changes), 'runtime_tested': False})
    run([TOOLS / 'PsBuild.exe', 'info-psb', '-i', '-1by1', '-k', key, '-l', '131', index_path.name], pack, 'pack.log')
    for name in (f'{kind}_info.psb.m', f'{kind}_body.bin'):
        shutil.copy2(pack / name, readback / name)
    run([TOOLS / 'PsbDecompile.exe', 'info-psb', '-k', key, '-l', '131', '-a', '-o', readback, f'{kind}_info.psb.m'], readback, 'readback.log')
    output_index = read(readback / index_path.name)
    if set(output_index['file_info']) != set(index['file_info']):
        raise ValueError('Archive member inventory changed')
    checked, raw_checked, raw_translated = ([], [], [])
    for name, expected in documents.items():
        json_path = readback / kind / f'{name}{suffix}.json'
        if read(json_path) != expected:
            raise ValueError(f'Native archive readback differs from exact expected document: {name}')
        checked.append({'member': name, 'expected_json_sha256': hashlib.sha256(json.dumps(expected, ensure_ascii=False, sort_keys=True).encode()).hexdigest(), 'native_bytes': output_index['file_info'][name][1], 'readback_json_sha256': sha(json_path)})
    for name, expected in original_binary.items():
        source_expected = expected
        if name in raw_overrides:
            expected = raw_overrides[name]['target']
        file = readback / kind / f'{name}{suffix}'
        actual = {'bytes': file.stat().st_size, 'sha256': sha(file)}
        if actual != expected:
            raise ValueError(f'Binary-only native member changed: {name}')
        if name in raw_overrides:
            raw_translated.append({'member': name, **actual, 'source': source_expected, 'receipt': raw_overrides[name]['receipt'], 'only_field_changed': 'root[54][0]', 'offsets_outside_label_byte_identical': True})
        else:
            raw_checked.append({'member': name, **actual})
    extents = sorted(((value[0], value[0] + value[1], name) for name, value in output_index['file_info'].items()))
    body_bytes = (pack / f'{kind}_body.bin').stat().st_size
    for i, (start, end, name) in enumerate(extents):
        if start < 0 or end <= start or end > body_bytes or (i and start < extents[i - 1][1]):
            raise ValueError(f'Invalid or overlapping archive extent: {name}')
    if {path: sha(Path(path)) for path in source_hashes} != source_hashes:
        raise ValueError('Original archive inputs changed during build')
    if {path: sha(Path(path)) for path in inputs} != inputs:
        raise ValueError('Reviewed proposal input changed during build')
    report = {'date': '2026-12-04', 'status': 'PASS', 'kind': kind, 'output_root': str(root), 'members': len(index['file_info']), 'structured_members_readback_equal': len(checked), 'raw_members_byte_equal': raw_checked, 'field_proposals': len(changes), 'raw_members_translated_exact': raw_translated, 'changed_fields': sum((x['changed'] for x in changes)), 'field_surfaces': dict(Counter((x['surface'] for x in changes))), 'source_hashes': source_hashes, 'proposal_inputs': inputs, 'info_bytes': (pack / f'{kind}_info.psb.m').stat().st_size, 'info_sha256': sha(pack / f'{kind}_info.psb.m'), 'body_bytes': body_bytes, 'body_sha256': sha(pack / f'{kind}_body.bin'), 'index_extents_valid': True, 'inverse_ledger_recovers_all_original_structures': True, 'independent_native_archive_readback': True, 'structured_members': checked, 'field_change_ledger_sha256': sha(root / 'field_change_ledger.json'), 'reading_corrections_separate_from_layout': reading_corrections, 'internal_map_choice_keys_preserved': len(internal_map_choices_preserved), 'source_iso_modified': False, 'runtime_tested': False}
    write(args.report, report)
    write(root / 'archive_validation.json', report)
    write(root / 'checkpoint.json', {'status': 'PASS', 'report_sha256': sha(args.report), 'runtime_tested': False})
    print(json.dumps({k: v for k, v in report.items() if k not in ['structured_members', 'proposal_inputs', 'source_hashes', 'raw_members_byte_equal']}, ensure_ascii=False))
if __name__ == '__main__':
    main()
