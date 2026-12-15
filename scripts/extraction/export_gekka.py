"""Export the hash-locked PC SaiSys dialect of [JP]月下の契り."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct

from _lib.safeio import preflight_targets, write_new

CODE_SHA256 = 'B38C975BF346D1E4E54B0479ED291DE5BCD5BFC2E18778C7162590BCC44F83E3'
DATA_SHA256 = 'edcdd8e35de90e3de032de1f81611d2e920bc50a935a9b8ccb8eedf6cf0b0494'.upper()
TEXT_SHA256 = '303580D15E71F0EC971B400BB01B481EBEABC0C4AECE3A391BFBD3BA898A57C2'
MESSAGE = 0xA9F7
OPTION = 0xABEB
CALL_END = 0x8000000C
SCENE = 0x80070007
GROUP_END = 0xAC15
UNREFERENCED = {
    'compiler_and_capacity_diagnostics': 10,
    'script_test_strings': 16,
    'cg_gallery_labels': 14,
    'event_gallery_labels': 18,
    'trial_and_system_text': 5,
    'scene_menu_and_return_text': 4,
}


def sha256(data):
    return hashlib.sha256(data).hexdigest().upper()


def project_message(speaker, body):
    if speaker and not speaker.endswith('\r'):
        raise ValueError('Speaker lacks CR terminator')
    return speaker.removesuffix('\r') + re.sub(r'\r　?', '', body)


def group_choices(options, group_ends):
    groups, previous, group_number = [], -1, 0
    for end in group_ends:
        members = [row for row in options if previous < row['code_word'] < end]
        if members:
            group_number += 1
            groups.append(len(members))
            for row in members:
                row['group'] = group_number
        previous = end
    return groups


def japanese_candidates(pool, referenced):
    return sorted(key for key, record in pool.items()
                  if key not in referenced and re.search('[ぁ-ん一-龥]', record['text']))


def load_sources(script_dir):
    script_dir = Path(script_dir)
    code_path, data_path = script_dir/'Code.ssb', script_dir/'Data.ssb'
    code, encrypted = code_path.read_bytes(), data_path.read_bytes()
    if sha256(code) != CODE_SHA256:
        raise ValueError('Unexpected Code.ssb hash')
    if sha256(encrypted) != DATA_SHA256:
        raise ValueError('Unexpected Data.ssb hash')
    if len(code) != 271214*4:
        raise ValueError('Unexpected Code.ssb size')
    words = struct.unpack('<271214I', code)
    plain = encrypted.translate(bytes(value ^ 0xAA for value in range(256)))
    pool, cursor = {}, 0
    for match in re.finditer(rb'[^\0]+', plain):
        if any(plain[cursor:match.start()]) or match.start() % 4:
            raise ValueError('Data.ssb has nonzero gap or unaligned record')
        raw = match.group()
        pool[match.start()//4] = {
            'offset': match.start(), 'bytes': len(raw),
            'raw_hex': raw.hex().upper(), 'text': raw.decode('cp932', 'strict'),
        }
        cursor = match.end()
    if any(plain[cursor:]) or len(pool) != 25033 or not pool.keys() <= set(words):
        raise ValueError('Unexpected Data.ssb pool structure')
    return code, encrypted, words, pool


def extract(script_dir):
    code, encrypted, words, pool = load_sources(script_dir)
    scenes, messages, options, excluded = [], [], [], []
    for pos, value in enumerate(words):
        if value == SCENE and pos and words[pos-1] in pool:
            scenes.append((pos, pool[words[pos-1]]['text']))
        if value in (MESSAGE, OPTION) and words[pos+1:pos+2] != (CALL_END,):
            continue
        if value == MESSAGE:
            if words[pos+1] != CALL_END or pos < 7:
                raise ValueError(f'Malformed message call at word {pos}')
            name_key, zero, flag, first_key, copy_key, style, id_key = words[pos-7:pos]
            if zero or style != 0x11 or any(key not in pool for key in (first_key, copy_key, id_key)):
                raise ValueError(f'Unexpected message parameters at word {pos}')
            speaker = pool[name_key]['text'] if name_key else ''
            first, copy = pool[first_key], pool[copy_key]
            message_id = pool[id_key]['text']
            if first['raw_hex'] != copy['raw_hex'] or not re.fullmatch(r'M[0-9]+', message_id):
                raise ValueError(f'Message copy or ID mismatch at word {pos}')
            if flag != 1 + first['text'].count('\r') + bool(speaker):
                raise ValueError(f'Message line-count mismatch at word {pos}')
            if speaker and not speaker.endswith('\r'):
                raise ValueError(f'Invalid speaker record at word {pos}')
            scene = next((label for scene_pos, label in reversed(scenes) if scene_pos < pos), None)
            text = project_message(speaker, first['text'])
            if not scene or not text.strip() or re.search(r'[\x00-\x1f\x7f]', text):
                raise ValueError(f'Invalid message display at word {pos}')
            messages.append({
                'kind': 'message', 'code_word': pos, 'scene': scene,
                'message_id': message_id, 'speaker': pool.get(name_key),
                'body': first, 'body_copy': copy, 'line_flag': flag,
                'text': text,
            })
        if value == OPTION:
            if words[pos+1] != CALL_END or pos < 8:
                raise ValueError(f'Malformed option call at word {pos}')
            target, option = pool.get(words[pos-8]), pool.get(words[pos-2])
            if target and re.fullmatch(r'LSTORY[0-9]+', target['text']) and option:
                options.append({
                    'kind': 'choice', 'code_word': pos, 'target': target,
                    'option': option, 'text': option['text'],
                })
            else:
                excluded.append({
                    'code_word': pos,
                    'kind': 'menu' if option else 'control',
                    'option': option,
                })
    if len(messages) != 5889 or len({row['message_id'] for row in messages}) != 5889:
        raise ValueError('Unexpected message count or duplicate M ID')
    if Counter(bool(row['speaker']) for row in messages) != {True: 3315, False: 2574}:
        raise ValueError('Unexpected speaker distribution')
    if len({row['speaker']['text'] for row in messages if row['speaker']}) != 22:
        raise ValueError('Unexpected distinct speaker count')
    soft_breaks = sum(row['body']['text'].count('\r') for row in messages)
    merged_indent = sum(row['body']['text'].count('\r　') for row in messages)
    if (soft_breaks, merged_indent) != (2368, 347):
        raise ValueError('Unexpected soft-break distribution')
    if len(options) != 35 or Counter(row['kind'] for row in excluded) != {'menu': 9, 'control': 6}:
        raise ValueError('Unexpected story/menu option counts')
    if len({row['target']['text'] for row in options}) != 35:
        raise ValueError('Duplicate story-route target')
    scene_labels = {label for _, label in scenes}
    if not {row['target']['text'] for row in options} <= scene_labels:
        raise ValueError('Story route lacks a scene label')
    group_ends = [pos for pos, value in enumerate(words) if value == GROUP_END]
    group_sizes = group_choices(options, group_ends)
    if Counter(group_sizes) != {2: 16, 3: 1}:
        raise ValueError('Unexpected story-choice group boundaries')
    referenced = set()
    for row in messages:
        pos = row['code_word']
        referenced.update(words[pos-7:pos])
    for row in options + excluded:
        pos = row['code_word']
        referenced.update(words[pos-8:pos])
    for pos, value in enumerate(words):
        if value == SCENE and pos:
            referenced.add(words[pos-1])
    candidates = japanese_candidates(pool, referenced)
    unreferenced = len(candidates)
    if sum(UNREFERENCED.values()) != unreferenced or unreferenced != 67:
        raise ValueError('Unexpected unreferenced text-pool accounting')
    events = sorted(messages + options, key=lambda row: row['code_word'])
    if len(events) != 5924:
        raise ValueError('Unexpected reading-line count')
    texts = [row['text'] for row in events]
    text_bytes = ('\ufeff'+'\n'.join(texts)+'\n').encode('utf-8')
    if sha256(text_bytes) != TEXT_SHA256:
        raise ValueError('Reading output digest mismatch')
    manifest = {
        'sources': {
            'SCRIPT/CODE.SSB;1': {'bytes': len(code), 'sha256': CODE_SHA256},
            'SCRIPT/DATA.SSB;1': {'bytes': len(encrypted), 'sha256': DATA_SHA256},
        },
        'decoding': 'Data.ssb XOR 0xAA; NUL-separated, four-byte-aligned strict CP932 records',
        'message_opcode': '0xA9F7', 'choice_opcode': '0xABEB',
        'choice_group_end': '0xAC15', 'display_call_end': '0x8000000C',
        'scenes': scenes, 'messages': len(messages),
        'named_messages': 3315, 'distinct_speakers': 22,
        'soft_breaks': soft_breaks, 'merged_fullwidth_indents': merged_indent,
        'choices': len(options), 'choice_groups': group_sizes,
        'excluded_menu_or_control_calls': excluded,
        'japanese_candidate_pool_keys': candidates,
        'unreferenced_text_classification': UNREFERENCED,
        'reading_format': 'UTF-8 BOM, LF, no blank lines; static display-call order',
        'runtime_click_semantics': 'static source submission only; runtime wait and clear behavior unverified',
        'output': {'bytes': len(text_bytes), 'sha256': TEXT_SHA256},
    }
    for number, row in enumerate(events, 1):
        row['line'] = number
    map_bytes = ''.join(json.dumps(row, ensure_ascii=False)+'\n' for row in events).encode('utf-8')
    return text_bytes, map_bytes, (json.dumps(manifest, ensure_ascii=False, indent=2)+'\n').encode('utf-8'), manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('script_dir', type=Path, help='Folder with the verified Code.ssb and Data.ssb copies')
    parser.add_argument('--text', type=Path, required=True)
    parser.add_argument('--map', type=Path, required=True)
    parser.add_argument('--manifest', type=Path, required=True)
    args = parser.parse_args()
    inputs = [args.script_dir/'Code.ssb', args.script_dir/'Data.ssb']
    outputs = preflight_targets([args.text, args.map, args.manifest], inputs)
    if len({str(path).casefold() for path in outputs}) != 3 or any(not path.parent.is_dir() for path in outputs):
        parser.error('Outputs must be three distinct new files in existing directories')
    text_bytes, map_bytes, manifest_bytes, manifest = extract(args.script_dir)
    for path, content in zip(outputs, (text_bytes, map_bytes, manifest_bytes)):
        write_new(path, content)
    print(json.dumps({'lines': manifest['messages']+manifest['choices'],
                      'text_bytes': len(text_bytes), 'text_sha256': TEXT_SHA256,
                      'mapping_rows': manifest['messages']+manifest['choices']}, ensure_ascii=False))


if __name__ == '__main__':
    main()
