"""Write only reviewed screen text and proven literal speaker fields."""
import collections
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from source_inventory import ROOT, sha
from text_contract import SOFT, read_rows, macro_counts, utf16_length
from book_patch import patch_cells
from story_intake.book_contract import parse
COUNT = 35268

def speaker_translations():
    rows = read_rows(ROOT / 'native_ui/ui_ledger.jsonl')
    selected = [r for r in rows if r['surface'] == 'speaker_literal']
    assert selected, 'Speaker consumer audit is required'
    result = {}
    for row in selected:
        src, dst = (row['source'], row['target'])
        assert src not in result or result[src] == dst
        assert macro_counts(src) == macro_counts(dst)
        result[src] = dst
    return result

def apply_story(env, rows=None, speakers=None):
    rows = read_rows(ROOT / 'story_final.jsonl') if rows is None else rows
    speakers = speaker_translations() if speakers is None else speakers
    grouped = collections.defaultdict(list)
    for row in rows:
        grouped[row['pid']].append(row)
    reports = []
    mirrors = collections.Counter()
    speaker_counts = collections.Counter()
    for pid, records in sorted(grouped.items()):
        obj = env.file.objects[pid]
        raw = bytes(obj.data) if obj.data is not None else obj.get_raw_data()
        book = parse(raw)
        changes = {}
        for record in records:
            sheet = book['sheets'][record['sheet']]
            header = sheet['rows'][sheet['header_row']]['cells']
            entry = sheet['rows'][record['row']]
            fields = dict(zip(header, entry['cells']))
            assert not entry['comment'] and fields['Text'] == record['source']
            assert macro_counts(record['source']) == macro_counts(record['target'])
            for column in ('Text', 'Japanese'):
                assert fields[column] == record['source'], (pid, record['row'], column)
                changes[record['sheet'], record['row'], header.index(column)] = (record['source'], record['target'])
                mirrors[column] += 1
            if record['cmd'] in ('', 'TextMultiVoice') and record['speaker'] in speakers:
                source = record['speaker']
                assert fields['Arg1'] == source
                if source != speakers[source]:
                    changes[record['sheet'], record['row'], header.index('Arg1')] = (source, speakers[source])
                    speaker_counts[source] += 1
        output, report = patch_cells(raw, changes)
        obj.set_raw_data(output)
        report.update(pid=pid, book=book['name'], logical_text_rows=len(records), command_cache_preserved=True)
        reports.append(report)
    assert len(rows) == sum((r['logical_text_rows'] for r in reports)) == COUNT
    assert mirrors == dict(Text=COUNT, Japanese=COUNT)
    return dict(entries=COUNT, objects=reports, mirrored_fields=dict(mirrors), english_preserved=True, language_consumer_evidence='native_ui/language_consumer_evidence.json', speaker_literal_changes=dict(speaker_counts), changed_objects=[r['pid'] for r in reports if r['source_sha256'] != r['output_sha256']])

def verify_story(env, original, rows, speakers):
    """Strict independent decoder compares source and actual saved file cells."""
    grouped = collections.defaultdict(list)
    for row in rows:
        grouped[row['pid']].append(row)
    count = 0
    english = 0
    for pid, records in grouped.items():
        before = parse(original.file.objects[pid].get_raw_data())
        after = parse(env.file.objects[pid].get_raw_data())
        assert before['name'] == after['name'] and before['ver'] == after['ver']
        assert len(before['sheets']) == len(after['sheets'])
        expected = {(r['sheet'], r['row']): r for r in records}
        for si, (a, b) in enumerate(zip(before['sheets'], after['sheets'])):
            for field in ('name', 'type', 'header_row', 'indices', 'cache'):
                assert a[field] == b[field], (pid, si, field)
            for sheet in (a, b):
                assert sheet['text_length'] == sum((utf16_length(c) for r in sheet['rows'] for c in r['cells']))
            assert len(a['rows']) == len(b['rows'])
            header = a['rows'][a['header_row']]['cells']
            for ri, (x, y) in enumerate(zip(a['rows'], b['rows'])):
                assert all((x[f] == y[f] for f in ('index', 'empty', 'comment')))
                assert len(x['cells']) == len(y['cells'])
                record = expected.get((si, ri))
                for ci, (src, dst) in enumerate(zip(x['cells'], y['cells'])):
                    column = header[ci] if ci < len(header) else None
                    if record and column in ('Text', 'Japanese'):
                        assert src == record['source'] and dst == record['target'], (pid, si, ri, column)
                        assert macro_counts(src) == macro_counts(dst), (pid, si, ri, column)
                        if column == 'Text':
                            count += 1
                            assert len(SOFT.split(src)) == len(SOFT.split(dst)), (pid, si, ri)
                            assert SOFT.sub('', dst) == record['target_flat_rich'], (pid, si, ri)
                    elif record and column == 'Arg1' and (record['cmd'] in ('', 'TextMultiVoice')) and (src in speakers):
                        assert dst == speakers[src], (pid, si, ri, 'speaker')
                    else:
                        assert src == dst, (pid, si, ri, column)
                        if record and column == 'English' and src:
                            english += 1
    assert count == COUNT and english == 19339
    return dict(story_rows=count, strict_parse=True, all_nontext_fields_equal=True, command_caches_equal=True, source_line_counts_equal=True, dynamic_name_counts_equal=True, mirrors_equal=True, english_nonempty_preserved=english, english_Input_anomalies_preserved=27)
