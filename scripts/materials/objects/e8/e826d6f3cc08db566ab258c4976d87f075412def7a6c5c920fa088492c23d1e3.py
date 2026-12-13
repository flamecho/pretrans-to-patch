"""Typed native display arguments, including low-frequency three-line branches."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *
from bisect import bisect_left

def argument_literal(raw, at, index):
    op, count, size = struct.unpack_from('<3I', raw, at)
    assert index < count
    field = struct.unpack_from('<I', raw, at + 12 + index * 12)[0]
    if not 0 < field < 1073741824:
        return None
    assert at + 12 + 12 * count <= field < at + size
    kind, words, one, length = struct.unpack_from('<4I', raw, field)
    assert kind == 0 and one == 1 and (words * 4 == length) and (length >= 4)
    assert field + 16 + length <= at + size
    data = raw[field + 16:field + 16 + length]
    end = data.index(0)
    assert not any(data[end:]) and end + 4 & ~3 == length
    return (field, data[:end].decode('utf-8'))

def native_array_callees(raw, records, text_op):
    starts = [r[0] for r in records]
    candidates = {r[1] for r in records if r[2] == 8 and 4096 <= r[1] < 1073741824}
    proven = set()
    for target in candidates:
        i = bisect_left(starts, target)
        body = []
        for row in records[i:i + 60]:
            if row[1:4] == (0, 0, 16):
                break
            body.append(row)
        if any((value == 'def_name' for row in body for _, value in row[4])) and sum((row[1] == text_op for row in body)) == 6:
            proven.add(target)
    return proven

def groups(raw, records, text_op, name_op, array_ops):
    output, current = ([], [])

    def flush():
        nonlocal current
        if not current:
            return
        period = legacy._period_length(current)
        for start in range(0, len(current), period):
            items = current[start:start + period]
            variants = [[row['base'] for row in items]]
            if any((row['alternative'] is not None for row in items)):
                variants.append([row['alternative'] or row['base'] for row in items])
            if any((value for variant in variants for _, value in variant)):
                output.append({'kind': 'scenario', 'source': legacy.source_text(variants[0]), 'variants': variants})
        current = []
    arrays = native_array_callees(raw, records, text_op)
    assert set(array_ops) <= arrays, ('heuristic array requires native branch review', array_ops, arrays)
    for at, op, count, length, fields in records:
        if op in (legacy.STORY_WAIT, legacy.STORY_GOTO):
            flush()
            continue
        if any((legacy.SURE_RE.fullmatch(value) for _, value in fields)):
            choices = [(field, value) for field, value in fields if not legacy.SURE_RE.fullmatch(value) and legacy.has_japanese_script(value)]
            if choices:
                flush()
                output.extend(({'kind': 'choice', 'source': legacy.source_text([item]), 'variants': [[item]]} for item in choices))
                continue
        if op == name_op:
            continue
        if op == text_op:
            assert count == 1
            literal = argument_literal(raw, at, 0)
            if literal is not None:
                current.append({'base': literal, 'alternative': None})
            else:
                flush()
        elif op in arrays:
            assert count == 8
            literals = [argument_literal(raw, at, i) for i in (1, 2, 3, 5, 6, 7)]
            if not all((row is not None for row in literals)):
                assert not any((row and legacy.has_japanese_script(row[1]) for row in literals)), (hex(at), 'mixed literal/dynamic name branch')
                flush()
                continue
            for base, alt in zip(literals[:3], literals[3:]):
                current.append({'base': base, 'alternative': alt})
    flush()
    return (output, arrays)

def main():
    exact, normalized, *_ = legacy.load_translation_index(WORK / 'translation.sqlite')
    pages, other, files = ([], [], [])
    for index, path in enumerate(sorted((WORK / 'source').rglob('*.DAT'))):
        raw = path.read_bytes()
        records = legacy.parse_stcm_commands(path)
        text_op, name_op, arrays = roles.classify(records)
        display, arrays = groups(raw, records, text_op, name_op, arrays)
        relative = path.relative_to(WORK / 'source').as_posix()
        selected = set()
        for gi, group in enumerate(display):
            candidate = legacy.resolve_story_translation(group['source'], group, exact, normalized)
            variants = [[{'field': field, 'text': text} for field, text in variant] for variant in group['variants']]
            selected.update((v['field'] for variant in variants for v in variant))
            pages.append({'file': relative, 'group_index': gi, 'kind': group['kind'], 'source': group['source'], 'variants': variants, 'donor': list(candidate) if candidate else None, 'text_op': text_op, 'name_op': name_op, 'array_ops': sorted(arrays)})
        ex = exports(raw)
        for at, op, count, size, fields in records:
            for field, text in fields:
                if field not in selected and legacy.has_japanese_script(text):
                    other.append({'file': relative, 'command': at, 'opcode': op, 'arguments': count, 'field': field, 'text': text, 'role': 'nameplate' if op == name_op else 'unclassified_literal', 'after_story_export': any((e['address'] <= at for e in ex if e['name'].startswith('sure') or e['name'] == 'init'))})
        files.append({'file': relative, 'text_op': text_op, 'name_op': name_op, 'array_ops': sorted(arrays), 'commands': len(records), 'pages': len(display)})
        if index % 65 == 64:
            progress(f'按原生实参补盘：{index + 1}/442个DAT，当前{len(pages)}个完整消息/选项组；包含空软行、短句和全部默认名/自定义名分支。')
    dump('display_inventory/pages.json', pages)
    dump('display_inventory/other_literals.json', other)
    dump('display_inventory/files.json', files)
    missing = Counter((p['source'] for p in pages if not p['donor']))
    dump('display_inventory/unmatched_unique.json', dict(missing))
    print(json.dumps({'pages': len(pages), 'unmatched_unique': dict(missing), 'other_fields': len(other)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
