"""Export verified native records and controls without preparing patch payloads."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2defc25e90 as _ptp_config
from collections import Counter, defaultdict
from pathlib import Path
import hashlib
import json
import re
import sys
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK))
sys.path.insert(0, _ptp_config.value('input_16e0d059ee'))
from intake_grimmdc import REPORT, save
import grimmdc_pc_extract as game

def controls(text):
    result = []
    index = 0
    while index < len(text):
        if text[index] != '\x07':
            index += 1
            continue
        start = index
        subcode = ord(text[index + 1])
        index += 2
        if subcode in (1, 8, 12):
            end = text.find('\x00', index)
            index = len(text) if end < 0 else end + 1
        else:
            assert subcode in (6, 9)
        result.append({'offset_utf16_units': start, 'subcode': subcode, 'literal': text[start:index]})
    return result

def main():
    raw = (WORK / 'original-full-exec.dat').read_bytes()
    assert hashlib.sha256(raw).hexdigest() == game.EXEC_SHA256
    parsed = game.P.parse_exec(raw)
    events = list(game.P.events(parsed))
    message_rows = []
    other_rows = []
    source_characters = set()
    scope = None
    speaker = None
    visible = True
    counts = Counter()
    for event in events:
        kind = event['kind']
        counts[kind] += 1
        if kind == 'label':
            for label in event['labels']:
                match = re.fullmatch('malie_s(\\d+)', label)
                if match:
                    scope = int(match[1])
        elif kind == 'MALIE_NAME':
            speaker = event['text']
        elif kind == '_ms_clear':
            speaker = None
        elif kind == 'tag':
            match = re.fullmatch("<msgframe visibility='([^']+)'>", event['text'])
            if match:
                visible = match[1] == 'visible'
        if kind == 'message':
            index = event['index']
            offset, size = parsed['indices'][index]
            payload = parsed['strings'][offset:offset + size].decode('utf-16-le')
            assert payload == event['text']
            parts, tokens = game.decode(payload, 'ヘンリエッタ')
            for part in parts:
                source_characters.update(part)
            category = game.SYSTEM_MESSAGES.get(index, 'story')
            if any((first <= index <= last for first, last in game.UNUSED_PLACEHOLDERS)):
                category = 'unused_placeholder'
            message_rows.append({'index': index, 'pc': event['pc'], 'scope': scope, 'pool_offset': offset, 'bytes': size, 'raw': payload, 'speaker_raw': speaker, 'frame_visible': visible, 'controls': controls(payload), 'category': category, 'decoded_for_review': parts, 'patch_source': 'raw only; no name substitution or added quotes'})
            speaker = None
        if kind in ('MALIE_NAME', 'tag', 'FrameLayer_SendMessage', 'MALIE_LABLE'):
            other_rows.append({'scope': scope, **event})
    assert [row['index'] for row in message_rows] == list(range(26086))
    for name, rows in [('native-message-records.jsonl', message_rows), ('native-other-display-events.jsonl', other_rows)]:
        (WORK / name).write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in rows)), encoding='utf8')
    string_references = defaultdict(list)
    boundaries = set()
    for pc, opcode, arg, size in game.P.instructions(parsed['vm_code']):
        boundaries.add(pc)
        if opcode in (9, 10, 12):
            string_references[arg].append(pc)
    boundaries.add(len(parsed['vm_code']))
    assert all((offset in boundaries for name, offset in parsed['labels']))
    assert all((offset in boundaries for name, index, kind, offset in parsed['functions']))
    strings = [{'offset': offset, 'text': game.P.vm_string(parsed, offset), 'pcs': pcs} for offset, pcs in sorted(string_references.items())]
    save(REPORT / 'full-script-vm-string-references.json', strings)
    save(REPORT / 'native-text-inventory.json', {'resource_sha256': game.EXEC_SHA256, 'messages': len(message_rows), 'event_counts': dict(counts), 'instruction_and_label_boundaries_valid': True, 'dynamic_names_preserved': True, 'source_modified': False, 'patch_built': False, 'runtime_tested': False, 'scope_expanded_beyond_historical_reading_export': True})
    (REPORT / 'original-visible-body-characters.txt').write_text(''.join(sorted(source_characters)), encoding='utf8')
    print(json.dumps({'messages': len(message_rows), 'event_counts': dict(counts), 'referenced_vm_strings': len(strings), 'source_characters': len(source_characters)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
