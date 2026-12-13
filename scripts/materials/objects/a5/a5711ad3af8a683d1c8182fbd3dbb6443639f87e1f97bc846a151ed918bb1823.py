# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Strict Voltage AdvRun CSV reader for explicitly verified edition profiles."""
import collections
import hashlib
import json
import re
from pathlib import Path

def rendered(value, defaults):
    value = value.replace(';', ',').replace('/,/', ';').replace('/n/', '').rstrip('\t')
    for macro, name in defaults.items():
        value = value.replace(macro, name)
    if '/' in value:
        raise ValueError(f'unresolved macro or unexpected slash: {value!r}')
    if any((ord(c) < 32 or 57344 <= ord(c) <= 63743 or c == '�' for c in value)):
        raise ValueError(f'unresolved character: {value!r}')
    return value

def category(filename, routes):
    if filename.startswith('000000'):
        return '序章・導入'
    if filename[:3] in {'111', '211', '511'} and filename[3:5] == '00':
        return {'111': '共通第1巻', '211': '共通第2巻', '511': '共通第3巻'}[filename[:3]]
    return routes[filename[3:5]]

def extract(romfs, manifest, output, audit_dir, *, title_id, title, defaults, routes, script_name, expected_counts):
    meta = json.loads(manifest.read_text(encoding='utf-8'))
    if meta['title_id'] != title_id or meta['validation'] != 'PASS':
        raise ValueError('manifest does not match the verified edition Program NCA')
    snr = romfs / 'Data/StreamingAssets/snr'
    paths = sorted((p for p in snr.glob('*.csv') if not p.stem.endswith('_ENG')))
    if len(paths) != expected_counts['scripts'] or any((not script_name.fullmatch(p.name) for p in paths)):
        raise ValueError('unknown Japanese script inventory; reassess edition scope')
    expected = {name: size for name, size in meta['selected']}
    lines, mappings, jumps = ([], [], [])
    counts, groups = (collections.Counter(), collections.defaultdict(collections.Counter))
    hashes = hashlib.sha256()
    file_stats = {}
    for path in paths:
        raw = path.read_bytes()
        rel = path.relative_to(romfs).as_posix()
        if expected.get(rel) != len(raw):
            raise ValueError(f'manifest size mismatch: {rel}')
        hashes.update(path.name.encode('utf-8') + b'\x00' + hashlib.sha256(raw).digest())
        rows = [line.split(',') for line in raw.decode('utf-8-sig').splitlines()]
        names = {}
        for row in rows:
            if len(row) != 2 or (row[0] == '1' and names):
                break
            if row[0] in names or not row[0].isdigit():
                raise ValueError(f'invalid name table: {path.name}')
            names[row[0]] = row[1]
        if names.get('2') != 'ガイ' or names.get('11') != 'ジャスパー' or names.get('14') != 'グラス':
            raise ValueError(f'foreign or changed character table: {path.name}')
        group = groups[category(path.name, routes)]
        group['scripts'] += 1
        counts['scripts'] += 1
        section, prev_shape, prev_index, choices = (0, None, None, 0)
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
                prev_index, prev_shape = (0, len(row))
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
                if row[0] not in {'1', '2', '3'} or not re.match('【[' + row[0] + chr(65296 + int(row[0])) + ']】', row[1]):
                    raise ValueError(f'changed choice syntax: {path.name}:{lineno}')
                if choices == 1:
                    counts['choice_groups'] += 1
                text = rendered(row[1], defaults)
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
                        if not (snr / target).is_file() or not script_name.fullmatch(target):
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
                    elif i and len(rows[i - 1]) == 26 and (row[12:14] == rows[i - 1][12:14]) and (row[14] == '3'):
                        if row[11] != '1' or rows[i - 1][11] != '1' or (not (name.startswith('第') or row[13].startswith('第'))):
                            raise ValueError(f'unrecognized repeated effect text: {path.name}:{lineno}')
                        counts['title_fade_replay'] += 1
                        record['kind'] = 'title fade without new text'
                    else:
                        body, speaker = (rendered(row[13], defaults), rendered(name, defaults))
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
    if any((counts[k] != v for k, v in expected_counts.items())):
        raise ValueError(f'changed source profile: {dict(counts)}')
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('w', encoding='utf-8-sig', newline='\n') as out:
        out.write('\n'.join(lines) + '\n')
    summary = {'title': title, 'title_id': title_id, 'defaults': defaults, 'counts': dict(counts), 'groups': {k: dict(v) for k, v in groups.items()}, 'output_lines': len(lines), 'output_bytes': output.stat().st_size, 'output_sha256': hashlib.sha256(output.read_bytes()).hexdigest(), 'jp_inventory_sha256': hashes.hexdigest(), 'goto_targets': jumps, 'covered_files': len(file_stats), 'unresolved': 0, 'validation': 'PASS'}
    if audit_dir:
        audit_dir.mkdir(parents=True, exist_ok=True)
        (audit_dir / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        with (audit_dir / 'sources.jsonl').open('w', encoding='utf-8', newline='\n') as out:
            for record in mappings:
                out.write(json.dumps(record, ensure_ascii=False) + '\n')
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary
