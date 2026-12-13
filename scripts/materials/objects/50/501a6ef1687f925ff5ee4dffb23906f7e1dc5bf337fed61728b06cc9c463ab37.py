"""Inventory every typed source literal/table field and donor candidate."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *

def main():
    record_approval()
    exact, normalized, donor_count, corrections = legacy.load_translation_index(WORK / 'translation.sqlite')
    summary = Counter(donor_rows=donor_count)
    file_reports, pages, unused, tables = ([], [], [], [])
    all_exports = []
    for index, path in enumerate(sorted((WORK / 'source').rglob('*.DAT'))):
        raw = path.read_bytes()
        relative = path.relative_to(WORK / 'source').as_posix()
        if not raw.startswith(b'STCM2L'):
            unused.append({'file': relative, 'non_stcm_bytes': len(raw)})
            continue
        records = legacy.parse_stcm_commands(path)
        ex = exports(raw)
        all_exports.append({'file': relative, 'exports': ex})
        text_op, name_op, arrays = roles.classify(records)
        groups = legacy.extract_groups(records, text_op, name_op, arrays)
        selected_fields = set()
        file_counts = Counter()
        for gindex, group in enumerate(groups):
            candidate = legacy.resolve_story_translation(group['source'], group, exact, normalized)
            variants = []
            for variant in group['variants']:
                selected_fields.update((field for field, _ in variant))
                variants.append([{'field': field, 'text': value} for field, value in variant])
            pages.append({'file': relative, 'group_index': gindex, 'kind': group['kind'], 'source': group['source'], 'variants': variants, 'donor': list(candidate) if candidate else None, 'text_op': text_op, 'name_op': name_op, 'array_ops': sorted(arrays)})
            file_counts['groups'] += 1
            file_counts[candidate[1] if candidate else 'unmatched_groups'] += 1
        for at, op, n, size, strings in records:
            for field, value in strings:
                if field in selected_fields or not legacy.has_japanese_script(value):
                    continue
                role = 'nameplate' if op == name_op else 'unclassified_literal'
                unused.append({'file': relative, 'command': at, 'opcode': op, 'arguments': n, 'field': field, 'text': value, 'role': role, 'near_export': max((e for e in ex if e['address'] <= at), key=lambda e: e['address'], default=None)})
                file_counts[role] += 1
        file_reports.append({'file': relative, 'commands': len(records), 'roles': {'text': text_op, 'name': name_op, 'arrays': sorted(arrays)}, 'counts': dict(file_counts)})
        summary.update(file_counts)
        if index and index % 65 == 0:
            progress(f'显示字段盘点：已解析{index + 1}个DAT；当前分组{len(pages)}、未分类/名札字段{len(unused)}。尚未回写脚本。')
    for path in sorted((WORK / 'source/SYSTEM/DATABASE').iterdir()):
        if path.suffix == '.gstr':
            parsed = gstl.read(path.read_bytes())
            for row in parsed['rows']:
                source = row['value']
                if source:
                    candidate = legacy.resolve_translation(source, exact, normalized)
                    tables.append({'file': path.name, 'kind': 'GSTL', 'row': row['index'], 'key': row['key'], 'source': source, 'donor': list(candidate) if candidate else None, 'legacy_target': L.translate_gstr(path.name, row)})
        elif path.suffix == '.gbin':
            parsed = gbnl.read(path.read_bytes())
            for row in parsed['values']:
                source = row['text']
                if source:
                    candidate = legacy.resolve_translation(source, exact, normalized)
                    tables.append({'file': path.name, 'kind': 'GBNL', 'row': row['row'], 'column': row['column'], 'source': source, 'donor': list(candidate) if candidate else None, 'legacy_target': L.translate_gbin(path.name, row['row'], row['column'], source)})
    dump('text_inventory/pages.json', pages)
    dump('text_inventory/other_literals.json', unused)
    dump('text_inventory/tables.json', tables)
    dump('text_inventory/files.json', file_reports)
    dump('text_inventory/exports.json', all_exports)
    dump('text_inventory/donor_artifact_corrections.json', corrections)
    dump('text_inventory/summary.json', dict(summary))
    dump('text_inventory/unmatched_pages.json', [p for p in pages if p['donor'] is None])
    dump('text_inventory/nonexact_matches.json', [p for p in pages if p['donor'] and p['donor'][1] != 'sqlite.rengong.exact'])
    print(json.dumps({'counts': dict(summary), 'tables': len(tables), 'unmatched_unique': len({p['source'] for p in pages if p['donor'] is None}), 'other_opcodes': Counter((hex(r['opcode']) for r in unused if 'opcode' in r)), 'table_files': Counter((t['file'] for t in tables))}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
