#!/usr/bin/env python3
"""Extract verified Japanese Voltage AdvRun CSV scripts for Adoration's Kiss.

Requires the matching unpack manifest; refuses unknown editions or script families.
Only directly parsed narrative text is emitted. No translation or global deduplication.
"""
import argparse
import collections
import hashlib
import json
import re
from pathlib import Path

TITLE_ID = '0100050025CF6000'
TITLE = '[NS-JP]魔界王子と魅惑のナイトメア ～甘美の口づけ～'
DEFAULTS = {'/last_name/': '関口', '/first_name/': 'マユ', '/pet_name/': 'ロビン'}
ROUTES = {'07': 'ジャスパー', '08': 'ティーノ', '09': 'ナイト', '10': 'グラス'}
SCRIPT_NAME = re.compile(r'(?:000000[123]|(?:111|211|511)00(?:0[1-9]|1[0-5])|111(?:07|08|09|10)(?:0[1-9]|[12][0-9]|30)|11[23](?:07|08|09|10)31|115(?:07|08|09|10)(?:08|18|26))_\d{5}\.csv')


def rendered(value):
    value = value.replace(';', ',').replace('/,/', ';').replace('/n/', '').rstrip('\t')
    for macro, name in DEFAULTS.items():
        value = value.replace(macro, name)
    if '/' in value:
        raise ValueError(f'unresolved macro or unexpected slash: {value!r}')
    if any(ord(c) < 32 or 0xE000 <= ord(c) <= 0xF8FF or c == '\ufffd' for c in value):
        raise ValueError(f'unresolved character: {value!r}')
    return value


def category(filename):
    if filename.startswith('000000'):
        return '序章・導入'
    if filename[:3] in {'111', '211', '511'} and filename[3:5] == '00':
        return {'111': '共通第1巻', '211': '共通第2巻', '511': '共通第3巻'}[filename[:3]]
    return ROUTES[filename[3:5]]


def extract(romfs, manifest, output, audit_dir):
    meta = json.loads(manifest.read_text(encoding='utf-8'))
    if meta['title_id'] != TITLE_ID or meta['validation'] != 'PASS':
        raise ValueError('manifest is not the verified Adoration\'s Kiss Program NCA')
    snr = romfs / 'Data/StreamingAssets/snr'
    paths = sorted(p for p in snr.glob('*.csv') if not p.stem.endswith('_ENG'))
    if len(paths) != 939 or any(not SCRIPT_NAME.fullmatch(p.name) for p in paths):
        raise ValueError('unknown Japanese script inventory; reassess edition scope')
    expected = {name: size for name, size in meta['selected']}
    lines, mappings, jumps = [], [], []
    counts, groups = collections.Counter(), collections.defaultdict(collections.Counter)
    hashes = hashlib.sha256()
    file_stats = {}
    for path in paths:
        raw = path.read_bytes()
        rel = path.relative_to(romfs).as_posix()
        if expected.get(rel) != len(raw):
            raise ValueError(f'manifest size mismatch: {rel}')
        hashes.update(path.name.encode('utf-8') + b'\0' + hashlib.sha256(raw).digest())
        rows = [line.split(',') for line in raw.decode('utf-8-sig').splitlines()]
        names = {}
        for row in rows:
            if len(row) != 2 or row[0] == '1' and names:
                break
            if row[0] in names or not row[0].isdigit():
                raise ValueError(f'invalid name table: {path.name}')
            names[row[0]] = row[1]
        # Per-file tables belong to this game; do not use later resource tables as names.
        if names.get('2') != 'ガイ' or names.get('11') != 'ジャスパー' or names.get('14') != 'グラス':
            raise ValueError(f'foreign or changed character table: {path.name}')
        group = groups[category(path.name)]
        group['scripts'] += 1
        counts['scripts'] += 1
        section, prev_shape, prev_index, choices = 0, None, None, 0
        emitted = 0
        for i, row in enumerate(rows):
            lineno = i + 1
            if len(row) not in {2, 4, 26} or not row[0].isdigit() or int(row[0]) < 1:
                raise ValueError(f'invalid CSV record: {path.name}:{lineno}')
            if row[0] == '1':
                if choices and choices != 3:
                    raise ValueError(f'incomplete choice group: {path.name}:{lineno}')
                choices = 0
                section += 1
                prev_index, prev_shape = 0, len(row)
            if len(row) != prev_shape or int(row[0]) <= prev_index:
                raise ValueError(f'invalid section sequence: {path.name}:{lineno}')
            prev_index = int(row[0])
            counts['physical_rows'] += 1
            record = {'source': path.name, 'row': lineno, 'section': section, 'index': int(row[0])}
            text = None
            if len(row) == 2:
                counts['table_rows'] += 1
                record['kind'] = 'name/resource table'
            elif len(row) == 4:
                choices += 1
                if row[0] not in {'1', '2', '3'} or not re.match('【' + row[0] + '】[:：]', row[1]):
                    raise ValueError(f'changed choice syntax: {path.name}:{lineno}')
                if choices == 1:
                    counts['choice_groups'] += 1
                # analySnr copies the entire field; getText(0) passes it to the UI.
                text = rendered(row[1])
                counts['choices'] += 1
                group['choices'] += 1
                record['kind'] = 'choice'
            else:
                counts['commands'] += 1
                if not row[13]:
                    counts['empty_text'] += 1
                    record['kind'] = 'effect/control without text'
                else:
                    counts['nonempty_text'] += 1
                    if row[13].endswith('\t'):
                        counts['trailing_tab_layout'] += 1
                        record['trailing_tab_layout'] = True
                    if row[12] and row[12] not in names:
                        raise ValueError(f'invalid speaker reference: {path.name}:{lineno}')
                    name = names.get(row[12], '')
                    if name == '/goto/':
                        target = row[13] + '.csv'
                        if not (snr / target).is_file() or not SCRIPT_NAME.fullmatch(target):
                            raise ValueError(f'missing/foreign goto: {path.name}:{lineno}:{target}')
                        jumps.append([path.name, lineno, target])
                        counts['goto'] += 1
                        record['kind'] = 'external goto'
                    elif row[13] == '/blank/':
                        counts['blank'] += 1
                        record['kind'] = 'blank display'
                    elif row[13] in {'＜選択してください＞', '＜選択してください＞ '}:
                        if row[12] or row[24] != '1':
                            raise ValueError(f'changed selection prompt: {path.name}:{lineno}')
                        counts['selection_ui_prompt'] += 1
                        record['kind'] = 'selection UI instruction'
                    elif i and len(rows[i-1]) == 26 and row[12:14] == rows[i-1][12:14] and row[14] == '3':
                        if row[11] != '1' or rows[i-1][11] != '1' or not (name.startswith('第') or row[13].startswith('第')):
                            raise ValueError(f'unrecognized repeated effect text: {path.name}:{lineno}')
                        counts['title_fade_replay'] += 1
                        record['kind'] = 'title fade without new text'
                    else:
                        body, speaker = rendered(row[13]), rendered(name)
                        text = body if speaker and body.startswith(speaker) else speaker + body
                        counts['messages'] += 1
                        group['messages'] += 1
                        record['kind'] = 'message'
                        record['speaker'] = speaker
            if text is not None:
                if not text.strip():
                    raise ValueError(f'empty rendered text: {path.name}:{lineno}')
                lines.append(text)
                record['output_line'] = len(lines)
                group['output_lines'] += 1
                emitted += 1
            mappings.append(record)
        if choices and choices != 3:
            raise ValueError(f'incomplete final choices: {path.name}')
        file_stats[path.name] = emitted
    if counts['nonempty_text'] != counts['messages'] + counts['goto'] + counts['blank'] + counts['title_fade_replay'] + counts['selection_ui_prompt']:
        raise ValueError('source text accounting mismatch')
    if len(lines) != counts['messages'] + counts['choices'] or len(mappings) != counts['physical_rows']:
        raise ValueError('source consumption mismatch')
    expected_counts = {'scripts': 939, 'commands': 40547, 'nonempty_text': 36176,
                       'choices': 360, 'choice_groups': 120, 'goto': 12,
                       'blank': 1, 'title_fade_replay': 165, 'selection_ui_prompt': 120}
    if any(counts[k] != v for k, v in expected_counts.items()):
        raise ValueError(f'changed source profile: {dict(counts)}')
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('w', encoding='utf-8-sig', newline='\n') as out:
        out.write('\n'.join(lines) + '\n')
    summary = {'title': TITLE, 'title_id': TITLE_ID, 'defaults': DEFAULTS,
               'counts': dict(counts), 'groups': {k: dict(v) for k, v in groups.items()},
               'output_lines': len(lines), 'output_bytes': output.stat().st_size,
               'output_sha256': hashlib.sha256(output.read_bytes()).hexdigest(),
               'jp_inventory_sha256': hashes.hexdigest(), 'goto_targets': jumps,
               'covered_files': len(file_stats), 'unresolved': 0, 'validation': 'PASS'}
    if audit_dir:
        audit_dir.mkdir(parents=True, exist_ok=True)
        (audit_dir / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        with (audit_dir / 'sources.jsonl').open('w', encoding='utf-8', newline='\n') as out:
            for record in mappings:
                out.write(json.dumps(record, ensure_ascii=False) + '\n')
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--romfs', type=Path, required=True)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--audit-dir', type=Path)
    args = parser.parse_args()
    extract(args.romfs, args.manifest, args.out, args.audit_dir)


if __name__ == '__main__':
    main()
