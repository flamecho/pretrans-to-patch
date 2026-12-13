"""Apply audited scenario translations without rewriting any game commands."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections
import hashlib
import json
import re
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from source_inventory import ROOT
from book_patch import patch_cells, slots
from native_ui.book_contract import parse
from story_intake import SOFT
from story_ledger import macro_counts

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def read_rows(path):
    return [json.loads(l) for l in path.read_text(encoding='utf8').splitlines()]

def finalize():
    rows = read_rows(ROOT / 'story_reflowed.jsonl')
    review_path = ROOT / 'semantic_review/overrides.jsonl'
    review_evidence = ROOT / 'semantic_review/evidence.json'
    if not review_path.exists() or not review_evidence.exists():
        raise ValueError('Semantic review has not finished')
    overrides = {(x['pid'], x['sheet'], x['row']): x for x in read_rows(review_path)}
    evidence = json.loads(review_evidence.read_text(encoding='utf8'))
    applied = []
    for row in rows:
        key = (row['pid'], row['sheet'], row['row'])
        if key not in overrides:
            continue
        change = overrides[key]
        assert row['target'] == change['before'], key
        assert SOFT.sub('', change['before']) == SOFT.sub('', change['after']), key
        assert len(SOFT.split(change['before'])) == len(SOFT.split(change['after'])), key
        assert macro_counts(change['before']) == macro_counts(change['after']), key
        row['target'] = change['after']
        row['layout']['manual_semantic_revision'] = change['reason']
        applied.append(key)
    assert set(applied) == set(overrides)
    out = ROOT / 'story_final.jsonl'
    out.write_text(''.join((json.dumps(x, ensure_ascii=False) + '\n' for x in rows)), encoding='utf8')
    report = dict(entries=len(rows), manual_wrap_revisions=len(applied), semantic_evidence=evidence, sha256=digest(out.read_bytes()))
    (ROOT / 'story_final_status.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    return (rows, report)

def speaker_translations():
    rows = read_rows(ROOT / 'native_ui/ui_ledger.jsonl')
    selected = [r for r in rows if r.get('surface') == 'speaker_literal']
    if not selected:
        raise ValueError('Speaker literal review missing')
    out = {}
    for r in selected:
        if r['source'] in out:
            assert out[r['source']] == r['target']
        out[r['source']] = r['target']
    return out

def apply_story(env, rows=None, speakers=None):
    if rows is None:
        rows = read_rows(ROOT / 'story_final.jsonl')
    if speakers is None:
        speakers = speaker_translations()
    obs = env.file.objects
    grouped = collections.defaultdict(list)
    for row in rows:
        grouped[row['pid']].append(row)
    reports = []
    source_cols = collections.Counter()
    speaker_counts = collections.Counter()
    for pid, records in sorted(grouped.items()):
        obj = obs[pid]
        raw = obj.get_raw_data()
        book = parse(raw)
        edits = {}
        for r in records:
            sheet = book['sheets'][r['sheet']]
            header = sheet['rows'][sheet['header_row']]['cells']
            cells = sheet['rows'][r['row']]['cells']
            fields = dict(zip(header, cells))
            assert fields.get('Text') == r['source'] and (not sheet['rows'][r['row']]['comment'])
            for col in ('Text', 'Japanese'):
                if col not in header or len(cells) <= header.index(col):
                    continue
                if not fields[col]:
                    continue
                assert fields[col] == r['source'], (pid, r['row'], col)
                edits[r['sheet'], r['row'], header.index(col)] = (r['source'], r['target'])
                source_cols[col] += 1
            if r['cmd'] in ('', 'TextMultiVoice') and r['speaker'] in speakers:
                before = r['speaker']
                after = speakers[before]
                assert fields['Arg1'] == before
                if before != after:
                    edits[r['sheet'], r['row'], header.index('Arg1')] = (before, after)
                    speaker_counts[before] += 1
        candidate, report = patch_cells(raw, edits)
        obj.set_raw_data(candidate)
        report.update(pid=pid, book=book['name'], logical_text_rows=len(records), cache_preserved=True, cache_counts=[len(s['cache']) for s in book['sheets']])
        reports.append(report)
    assert sum((r['logical_text_rows'] for r in reports)) == 55183
    return dict(objects=reports, entries=len(rows), mirrored_fields=dict(source_cols), speaker_literal_changes=dict(speaker_counts), changed_objects=[r['pid'] for r in reports if r['source_sha256'] != r['output_sha256']])

def verify_story(env, original, rows, speakers):
    """Independent strict decoder compares every row, control and cached cell."""
    grouped = collections.defaultdict(list)
    for r in rows:
        grouped[r['pid']].append(r)
    count = 0
    for pid, records in grouped.items():
        a = parse(original.file.objects[pid].get_raw_data())
        b = parse(env.file.objects[pid].get_raw_data())
        expected = {(r['sheet'], r['row']): r for r in records}
        assert a['name'] == b['name'] and a['ver'] == b['ver']
        assert len(a['sheets']) == len(b['sheets'])
        for si, (sa, sb) in enumerate(zip(a['sheets'], b['sheets'])):
            for f in ('name', 'type', 'header_row', 'indices', 'cache'):
                assert sa[f] == sb[f], (pid, si, f)
            assert sa['text_length'] == sum((len(c.encode('utf-16-le')) // 2 for r in sa['rows'] for c in r['cells']))
            assert sb['text_length'] == sum((len(c.encode('utf-16-le')) // 2 for r in sb['rows'] for c in r['cells']))
            assert len(sa['rows']) == len(sb['rows'])
            head = sa['rows'][sa['header_row']]['cells']
            for ri, (ra, rb) in enumerate(zip(sa['rows'], sb['rows'])):
                assert all((ra[f] == rb[f] for f in ('index', 'empty', 'comment')))
                assert len(ra['cells']) == len(rb['cells'])
                record = expected.get((si, ri))
                for ci, (ca, cb) in enumerate(zip(ra['cells'], rb['cells'])):
                    col = head[ci] if ci < len(head) else None
                    if record and col in ('Text', 'Japanese') and ca:
                        assert ca == record['source'] and cb == record['target'], (pid, si, ri, col)
                        assert macro_counts(ca) == macro_counts(cb), (pid, si, ri, col)
                        if col == 'Text':
                            count += 1
                            assert len(SOFT.split(ca)) == len(SOFT.split(cb)), (pid, ri)
                            assert SOFT.sub('', cb) == record['target_flat_rich'], (pid, ri)
                    elif record and col == 'Arg1' and (record['cmd'] in ('', 'TextMultiVoice')) and (ca in speakers):
                        assert cb == speakers[ca]
                    else:
                        assert ca == cb, (pid, si, ri, col)
    assert count == 55183
    return dict(story_rows=count, strict_parse=True, all_nontext_fields_equal=True, command_caches_equal=True, source_line_counts_equal=True, dynamic_name_counts_equal=True, mirrors_equal=True)
