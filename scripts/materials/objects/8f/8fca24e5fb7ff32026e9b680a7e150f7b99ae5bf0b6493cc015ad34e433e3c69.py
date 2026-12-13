"""Reflow only lines wider than the restored original font reference."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from context import *
sys.path.insert(0, str(WRAP))
import plan_revision as semantic
from job import shift_for, text_at

def main():
    font = read_font((TASK / 'fonts_final/advfont.ffu').read_bytes())
    semantic.old_layout.expanded = lambda token, stress=False: '' if MACRO.fullmatch(expanded(token, stress)) or token == '\t' else expanded(token, stress)
    semantic.old_layout.FONT = font
    semantic.old_layout.char_size.cache_clear()
    semantic.improve.cache_clear()
    field_maps = json.loads((WRAP / 'field_maps.json').read_text('utf-8'))
    prior_targets = {name: {int(k): v for k, v in values.items()} for name, values in json.loads((WRAP / 'combined_targets.json').read_text('utf-8')).items()}
    prior_offsets = {}
    source_scripts = {}
    with zipfile.ZipFile(TEXT_SOURCE) as archive:
        assert sha(TEXT_SOURCE.read_bytes()) == TEXT_SOURCE_SHA and archive.testzip() is None
        for name in ('STORY_01.cpk', 'STORY_02.cpk', 'SYSTEM.cpk'):
            blob = archive.read(PREFIX + name)
            path = TASK / 'text_source_cpks' / name
            path.parent.mkdir(exist_ok=True)
            assert not path.exists() or path.read_bytes() == blob
            path.write_bytes(blob)
            source = MemoryCpk(blob)
            old_archive = MemoryCpk((WRAP / 'baseline_cpks' / name).read_bytes())
            old_entries = {entry['name']: entry for entry in old_archive.entries}
            for entry in source.entries:
                if not entry['name'].endswith('.DAT'):
                    continue
                relative = Path(name).stem + '/' + entry['name']
                raw = source.raw(entry)
                source_scripts[relative] = raw
                old_entry = old_entries[entry['name']]
                old_raw = old_archive.raw(old_entry)
                shift = shift_for(old_raw, prior_targets.get(relative, {}))
                prior_offsets[relative] = {key: shift(value) for key, value in field_maps[relative].items()}
    save('source_field_maps.json', prior_offsets)
    pages, changes, pending, short = ([], [], [], [])
    targets = defaultdict(dict)
    counter = Counter()
    maximum = 0.0
    frozen = (BASE / 'wording_review/frozen_pages.jsonl').open(encoding='utf-8')
    planned = (WRAP / 'planned_pages.jsonl').open(encoding='utf-8')
    for a, b in zip(frozen, planned, strict=True):
        a, b = (json.loads(a), json.loads(b))
        assert (a['file'], a['group_index']) == (b['file'], b['group_index'])
        for vi, (source_variant, variant) in enumerate(zip(a['variants'], b['variants'], strict=True)):
            selector = f"{a['file']}:{a['group_index']}:{vi}"
            before = list(variant['lines'])
            actual = [text_at(source_scripts[a['file']], prior_offsets[a['file']][str(row['field'])]) for row in source_variant['source_fields']]
            assert actual == variant['field_values']
            for segment in variant['display_segments']:
                if all((max(measure(line, font), measure(line, font, True)) <= 872.001 for line in segment['lines'])):
                    continue
                assert a['kind'] == 'scenario'
                result = semantic.improve(segment['text'], tuple(segment['lines']))
                if result is None:
                    pending.append({'selector': selector, 'text': segment['text'], 'old_lines': segment['lines']})
                    continue
                lines, widths = result
                assert ''.join(lines) == segment['text']
                issues = semantic.risks(lines)
                if issues:
                    pending.append({'selector': selector, 'text': segment['text'], 'old_lines': segment['lines'], 'proposed': lines, 'risks': issues})
                    continue
                count = segment['source_field_count']
                values = [''] * (count - len(lines)) + lines if len(lines) <= count else lines[:count - 1] + ['#n'.join(lines[count - 1:])]
                segment.update(lines=lines, field_values=values)
            variant['lines'] = [line for part in variant['display_segments'] for line in part['lines']]
            variant['field_values'] = [value for part in variant['display_segments'] for value in part['field_values']]
            variant['widths'] = [max(measure(line, font), measure(line, font, True)) for line in variant['lines']]
            assert ''.join(variant['lines']) == source_variant['text']
            maximum = max(maximum, *variant['widths'])
            if before != variant['lines']:
                lengths = [len(semantic.lexical(line).strip('「」『』（）“”‘’ \t\u3000')) for line in variant['lines']]
                if min(lengths) < 6 or max(lengths) > min(lengths) * 3.5:
                    short.append({'selector': selector, 'lines': variant['lines'], 'lengths': lengths})
                changes.append({'selector': selector, 'exact_flattened_text': source_variant['text'], 'before': before, 'after': variant['lines'], 'widths': variant['widths']})
                for source, old, new in zip(source_variant['source_fields'], actual, variant['field_values'], strict=True):
                    if old != new:
                        field = str(prior_offsets[a['file']][str(source['field'])])
                        previous = targets[a['file']].setdefault(field, new)
                        assert previous == new
            counter['variants'] += 1
        counter['groups'] += 1
        pages.append(b)
        if counter['groups'] % 15000 == 0:
            record(f"按重新栅格化最终字距复排{counter['groups']}组，调整{len(changes)}个分支，待上下文处理{len(pending)}项。")
    with (TASK / 'planned_pages.jsonl').open('w', encoding='utf-8') as handle:
        for page in pages:
            handle.write(json.dumps(page, ensure_ascii=False) + '\n')
    save('script_targets.json', dict(targets))
    save('layout_changes.json', changes)
    save('pending_layout.json', pending)
    save('short_review.json', short)
    result = {'counts': dict(counter), 'changed_variants': len(changes), 'changed_files': len(targets), 'changed_fields': sum(map(len, targets.values())), 'pending': len(pending), 'short_review': len(short), 'maximum_width': maximum, 'runtime_tested': False}
    save('planner_summary.json', result)
    record(f'最终字库复排方案已保存，调整{len(changes)}个分支，待处理{len(pending)}项，短行待复核{len(short)}项。')
    print(json.dumps({**result, 'pending_examples': pending[:30], 'short_examples': short[:10]}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
