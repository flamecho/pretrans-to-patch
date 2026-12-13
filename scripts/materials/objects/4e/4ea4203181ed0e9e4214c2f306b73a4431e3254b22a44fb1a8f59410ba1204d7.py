raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
import collections
import json
import sqlite3
import zipfile
from pathlib import Path

def normalize_source(text):
    return ''.join((char for char in text if not char.isspace()))

def read_database(path):
    with zipfile.ZipFile(path) as archive:
        database_name = next((name for name in archive.namelist() if name.lower().endswith('.sqlite')), None)
        if database_name is None:
            raise ValueError('The translation archive has no SQLite database')
        data = archive.read(database_name)
        source_notes = {name: archive.read(name) for name in archive.namelist() if Path(name).name in {'LICENSE', '说明.txt'}}
    connection = sqlite3.connect(':memory:')
    connection.deserialize(data)
    rows = connection.execute('SELECT id, source, machineTrans, origin FROM artificialtrans ORDER BY id').fetchall()
    connection.close()
    return (database_name, rows, source_notes)

def lookup_translations(rows):
    exact = {}
    normalized = collections.defaultdict(dict)
    for row_id, source, payload, origin in rows:
        try:
            translation = json.loads(payload or '{}').get('rengong')
        except (TypeError, json.JSONDecodeError):
            translation = None
        if not source or not translation:
            raise ValueError(f'Missing rengong translation in source row {row_id}')
        if source in exact and exact[source][0] != translation:
            raise ValueError(f'Conflicting exact source translations in row {row_id}')
        exact[source] = (translation, row_id)
        normalized[normalize_source(source)][source] = (translation, row_id)
    return (exact, normalized)

def resolve_translation(text, exact, normalized):
    direct = exact.get(text)
    if direct is not None:
        return (direct[0], 'exact', direct[1])
    candidates = normalized.get(normalize_source(text), {})
    translations = {translation for translation, row_id in candidates.values()}
    if len(translations) == 1:
        matched_source = sorted(candidates)[0]
        translation, row_id = candidates[matched_source]
        return (translation, 'whitespace-normalized', row_id)
    if translations:
        return (None, 'ambiguous', None)
    return (None, 'missing', None)

def build_overlay(database_rows, text_path, source_map_path, output_path):
    exact, normalized = lookup_translations(database_rows)
    texts = Path(text_path).read_text(encoding='utf-8-sig').splitlines()
    mappings = json.loads(Path(source_map_path).read_text(encoding='utf-8'))
    if len(texts) != len(mappings):
        raise ValueError('The extracted text and source map have different row counts')
    original_sources = {row[1] for row in database_rows}
    aliases = {}
    counts = collections.Counter()
    unresolved = []
    covered_occurrences = collections.Counter()
    for text, mapping in zip(texts, mappings):
        kind = mapping.get('kind')
        if kind not in {'message', 'description'}:
            continue
        translation, method, source_row_id = resolve_translation(text, exact, normalized)
        counts[f'{kind}_{method}'] += 1
        if translation is None:
            unresolved.append({'line': mapping['line'], 'kind': kind, 'source': mapping['source'], 'text': text})
            continue
        covered_occurrences[kind] += 1
        if text in original_sources:
            if exact[text][0] != translation:
                raise ValueError(f"Exact database key changed at line {mapping['line']}")
            continue
        previous = aliases.get(text)
        if previous and previous['translation'] != translation:
            raise ValueError(f"Conflicting alias translations at line {mapping['line']}")
        if previous is None:
            aliases[text] = {'translation': translation, 'origin': f"SQLite artificialtrans source row {source_row_id}; {method}; {mapping['kind']}; {mapping['source']}"}
    if unresolved:
        raise ValueError(f'{len(unresolved)} displayed strings have no unique translation')
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = output_path.with_suffix(output_path.suffix + '.tmp')
    temporary_path.unlink(missing_ok=True)
    output = sqlite3.connect(temporary_path)
    output.execute('CREATE TABLE artificialtrans(id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT, machineTrans TEXT, origin TEXT)')
    output.executemany('INSERT INTO artificialtrans(id, source, machineTrans, origin) VALUES(?,?,?,?)', database_rows)
    output.executemany('INSERT INTO artificialtrans(source, machineTrans, origin) VALUES(?,?,?)', [(source, json.dumps({'rengong': row['translation']}, ensure_ascii=False), row['origin']) for source, row in aliases.items()])
    output.execute('CREATE INDEX idx_artificialtrans_source ON artificialtrans(source)')
    output.commit()
    integrity = output.execute('PRAGMA integrity_check').fetchone()[0]
    final_rows = output.execute('SELECT COUNT(*) FROM artificialtrans').fetchone()[0]
    output.close()
    if integrity != 'ok' or final_rows != len(database_rows) + len(aliases):
        temporary_path.unlink(missing_ok=True)
        raise ValueError('Generated SQLite failed its integrity or row-count check')
    temporary_path.replace(output_path)
    return {'database_rows': len(database_rows), 'alias_rows_added': len(aliases), 'overlay_rows': final_rows, 'matched_occurrences': dict(covered_occurrences), 'match_methods': dict(counts), 'unresolved': len(unresolved), 'sqlite_integrity': integrity}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--translation-zip', type=Path, required=True)
    parser.add_argument('--text', type=Path, required=True)
    parser.add_argument('--source-map', type=Path, required=True)
    parser.add_argument('--output-sqlite', type=Path, required=True)
    parser.add_argument('--output-zip', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    source_database, rows, source_notes = read_database(args.translation_zip)
    results = build_overlay(rows, args.text, args.source_map, args.output_sqlite)
    readme = _ptp_config.value('text_data_5b43fd04cc')
    args.output_zip.parent.mkdir(parents=True, exist_ok=True)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.output_zip, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as package:
        package.write(args.output_sqlite, '蒼天の彼方.sqlite')
        package.writestr('安装说明.txt', readme.encode('utf-8-sig'))
        package.writestr('translation_coverage.json', json.dumps(results, ensure_ascii=False, indent=2) + '\n')
        for name, data in source_notes.items():
            package.writestr(f'原译库资料/{Path(name).name}', data)
    results.update({'title': '[PC-JP]蒼天の彼方', 'source_database_archive': args.translation_zip.name, 'source_database_member': source_database, 'translation_field': 'artificialtrans.machineTrans.rengong', 'translation_disclaimer': 'Unproofread DeepSeek-V4.1-Flash machine translation; CC BY-NC-ND 4.0 source license.', 'native_game_files_modified': False, 'runtime_tested': False, 'package': args.output_zip.name, 'sqlite': args.output_sqlite.name})
    args.report.write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(results, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
