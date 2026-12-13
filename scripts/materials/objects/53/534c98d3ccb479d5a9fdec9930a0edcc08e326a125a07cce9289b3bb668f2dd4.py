from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
import json
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_haruka6_patch as builder

def audit(work: Path, check_capacity: bool) -> dict:
    resolver = builder.TranslationResolver(*builder.load_translations(work / 'translations.sqlite'))
    terms, _, _ = builder.load_dictionary_terms(resolver, work)
    main = (work / 'main.flat').read_bytes()
    table_offset = struct.unpack_from('<Q', main, 7480424)[0]
    native_codes = set(struct.unpack_from('<7294H', main, table_offset))
    report = {'runtime_tested': False, 'archives': {}}

    def encode_size(text: str) -> bytes:
        return b''.join((character.encode('ascii') if character.isascii() else b'\x81@' for character in text))

    def icon_codes(text: str) -> tuple[str, ...]:
        return tuple((character for character in text if builder.is_button_icon(character)))
    for game, game_key in (('ORG', 'main'), ('PK', 'fd')):
        archive = builder.CDAR(work / 'resources' / f'DATA_{game}.BIN')
        dictionary = builder.glossary_description_entry_indices(archive, game)
        counts = Counter()
        surfaces = Counter()
        excluded_roles = defaultdict(Counter)
        excluded_samples = defaultdict(dict)
        icons = Counter()
        issues = defaultdict(list)
        choice_candidates = []
        try:
            for entry in range(archive.count):
                head = archive.peek(entry, 4)
                if head in (b'GT1G', b'KTSS', b'CDAR') or head[:2] == b'PK':
                    continue
                data = archive.data(entry)
                instructions = builder.EXTRACTOR.walk_safe(data)
                indices = {record[0]: index for index, record in enumerate(instructions)}
                visible = builder.visible_messages(data)
                visible_offsets = {token['offset'] for message in visible for token in message['tokens'] if token['kind'] == 'text'}
                for message in builder.message_groups(data):
                    offsets = [token['offset'] for token in message['tokens'] if token['kind'] == 'text']
                    if not offsets or any((offset in visible_offsets for offset in offsets)):
                        continue
                    source = builder.EXTRACTOR.clean_message(message['source'])
                    target, _ = resolver.resolve(source)
                    if not any((character.isalpha() for character in source)):
                        kind = 'blank_or_punctuation'
                    elif source.startswith('イベント・'):
                        kind = 'event_reference_prefix'
                    elif source.isascii():
                        kind = 'ascii'
                    else:
                        kind = 'other'
                    last = indices[offsets[-1]]
                    role = ' '.join((f'{op:02x}' for _, op, _operand, text in instructions[last + 1:last + 4] if text is None))
                    excluded_roles[kind][role] += 1
                    excluded_samples[kind].setdefault(source, {'entry': entry, 'offset': offsets[0], 'target': target, 'tail': role})
                for message in visible:
                    counts['messages'] += 1
                    source = message['source']
                    target, method = resolver.resolve(source)
                    locator = {'entry': entry, 'offset': message['tokens'][0]['offset'], 'source': source}
                    if target is None:
                        issues['missing_translation'].append({**locator, 'method': method})
                        continue
                    if len(target) < 16 and any((word in target for word in ('说不出话', '说不出口', '说不出声'))):
                        choice_candidates.append({**locator, 'target': target})
                    native = icon_codes(source)
                    if native or icon_codes(target):
                        icons.update(native)
                        counts['icon_messages'] += 1
                        if native != icon_codes(target):
                            issues['icon_sequence'].append({**locator, 'target': target, 'native': native, 'translated': icon_codes(target)})
                    surface = builder.message_surface_key(message, instructions, indices, entry, dictionary)
                    surfaces[surface] += 1
                    if not check_capacity:
                        continue
                    width = builder.message_max_width(message, instructions, indices, entry, dictionary, builder.SOURCE_LAYOUT_WIDTHS)
                    adjusted, payloads, anchors, _, overrun = builder.allocate_message_translation(message, target, encode_size, resolver, terms[game_key], width)
                    parts, segments = builder.split_target_by_macros(message, adjusted)
                    expected_slots = sum((len(part_slots) for part_slots in segments)) if parts is not None else 0
                    actual_slots = sum((slot is not None for slot, _payload in payloads))
                    unplaced_parts = [part for part, part_slots in zip(parts or (), segments) if part and (not part_slots)]
                    if parts is not None and (expected_slots != actual_slots or unplaced_parts):
                        issues['no_text_slot_for_translation'].append({**locator, 'target': adjusted, 'surface': surface, 'expected_slots': expected_slots, 'allocated_slots': actual_slots, 'unplaced_parts': unplaced_parts})
                    counts['capacity_pass' if not overrun else 'capacity_fail'] += 1
                    if overrun:
                        issues['capacity'].append({**locator, 'target': adjusted, 'surface': surface, 'anchors': anchors, 'overrun': overrun, 'slots': [token['source'] for token in message['tokens'] if token['kind'] == 'text']})
                    elif not payloads:
                        counts['empty_text_allocation'] += 1
        finally:
            archive.close()
        report['archives'][game] = {'counts': counts, 'surface_messages': surfaces, 'icon_inventory': {character: {'count': count, 'cp932': character.encode('cp932').hex(), 'native_lookup': int.from_bytes(character.encode('cp932'), 'big') in native_codes} for character, count in sorted(icons.items())}, 'issues': issues, 'excluded_group_roles': excluded_roles, 'excluded_group_samples': excluded_samples, 'choice_candidates': choice_candidates}
    return report

def main() -> None:
    parser = argparse.ArgumentParser(description='Read-only Haruka 6 DX visible script and native symbol inventory.')
    parser.add_argument('--work', type=Path, default=builder.ROOT / _ptp_config.value('input_50171c237e'))
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--check-capacity', action='store_true')
    args = parser.parse_args()
    report = audit(args.work, args.check_capacity)
    with args.output.open('x', encoding='utf-8') as output:
        json.dump(report, output, indent=2, ensure_ascii=False)
        output.write('\n')
    for game, result in report['archives'].items():
        print(game, dict(result['counts']), {key: len(value) for key, value in result['issues'].items()}, sorted(result['icon_inventory']))
if __name__ == '__main__':
    main()
