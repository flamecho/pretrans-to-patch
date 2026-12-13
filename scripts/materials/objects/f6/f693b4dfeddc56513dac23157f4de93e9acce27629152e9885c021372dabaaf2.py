"""Read back phrase/wording decisions and simulate the parent's final merge."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections
import hashlib
import json
from pathlib import Path
import re
import sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build_reviews import ROOT, SOFT, TAG, RUBY, OPEN, CLOSE, read, sha, js, jsonl, key, init_native, macro_counts, measure_lines, boundary_issues, visible

def main():
    profiles, advance = init_native()
    baseline = {key(row): row for row in read(ROOT / 'story_intake/story_ledger.jsonl')}
    corpus = read(ROOT / 'story_reflowed.jsonl')
    overrides = {key(row): row for row in read(HERE / 'overrides.jsonl')}
    wording = {key(row): row for row in read(HERE / 'wording_overrides.jsonl')}
    phrase_reviews = read(HERE / 'phrase_reviews.jsonl')
    current_phrase = read(ROOT / 'wrap_phrase_review.jsonl')
    assert len(phrase_reviews) == len(current_phrase)
    assert [key(r) for r in phrase_reviews] == [key(r) for r in current_phrase]
    assert all((a['before'] == b['target'] for a, b in zip(phrase_reviews, current_phrase)))
    source_hashes = {name: sha(ROOT / name) for name in ('story_reflowed.jsonl', 'story_intake/story_ledger.jsonl', 'wrap_phrase_review.jsonl', 'font_layout/geometry.json', 'font_layout/advances_30.json', 'font_layout/native_formula.json', 'reflow_story.py')}
    originals = {key(r): r for r in corpus}
    counts = collections.Counter()
    all_issues = []
    line_metrics = []
    boundaries = []
    rich_samples = []
    window_samples = {}
    punctuation_candidates = []
    current_phrase_keys = {key(r) for r in current_phrase}
    observed_overrides = set()
    observed_wording = set()
    for row in corpus:
        selector = key(row)
        original = row['target']
        target = original
        if selector in overrides:
            change = overrides[selector]
            assert original == change['before'], selector
            assert SOFT.sub('', change['before']) == SOFT.sub('', change['after']), selector
            target = change['after']
            observed_overrides.add(selector)
        if selector in wording:
            change = wording[selector]
            assert SOFT.sub('', target) == SOFT.sub('', change['before']), selector
            target = change['after']
            observed_wording.add(selector)
        row = {**row, 'target': target}
        source_lines = len(SOFT.split(row['source']))
        lines = SOFT.split(target)
        counts['source_single_line' if source_lines == 1 else 'source_explicit_multiline'] += 1
        assert source_lines == len(lines), selector
        assert macro_counts(row['source']) == macro_counts(target), selector
        assert TAG.findall(SOFT.sub('', target)) == TAG.findall(baseline[selector]['target']), selector
        if selector not in wording:
            assert SOFT.sub('', target) == baseline[selector]['target'], selector
        assert not re.search('[ぁ-ゖァ-ヺ]', target), selector
        plain = re.sub('<[^<>]+>', '', SOFT.sub('', target))
        assert plain.count('「') == plain.count('」'), selector
        assert plain.count('『') == plain.count('』'), selector
        assert plain.count('（') == plain.count('）'), selector
        empty_tail = row['layout']['cut_kinds'] == ['source_empty_tail']
        issues = boundary_issues(target, empty_tail_allowed=empty_tail)
        all_issues.extend(({**dict(pid=row['pid'], sheet=row['sheet'], row=row['row']), **i} for i in issues))
        window = row['layout']['window']
        profile_name = 'Selection' if row['cmd'] == 'Selection' else window
        profile = profiles[profile_name]
        assert profile['pid'] == row['layout']['component'], selector
        widths = measure_lines(target, profile, advance)
        limit = profile['usable_width']
        if source_lines > 1:
            assert max(widths) <= limit + 0.001, (selector, widths, limit)
        elif max(widths) > limit + 0.001:
            counts['single_line_native_auto_wrap_allowed'] += 1
        counts['explicit_line_boundaries'] += max(0, source_lines - 1)
        counts['window_' + window] += 1
        line_metrics.append({'pid': row['pid'], 'sheet': row['sheet'], 'row': row['row'], 'window': window, 'line_widths': widths, 'width_limit': limit, 'source_lines': source_lines, 'wording_revision': selector in wording, 'line_revision': selector in overrides})
        item = {'pid': row['pid'], 'sheet': row['sheet'], 'row': row['row'], 'source': row['source'], 'target': target, 'window': window, 'font_size': profile['font_size'], 'char_spacing': profile['char_spacing'], 'line_widths': widths, 'width_limit': limit}
        if re.search('<(?!param=)', target):
            rich_samples.append({**item, 'disposition': 'all_source_rich_spans_checked_native_size_scope_ruby_emphasis_and_control_tags_preserved'})
        if profile_name not in window_samples:
            window_samples[profile_name] = {**item, 'disposition': 'source_window_state_and_exact_native_component_profile_verified'}
        if source_lines > 1 and selector not in current_phrase_keys:
            punctuation_candidates.append(item)
        for i, (before, after) in enumerate(zip(lines, lines[1:])):
            boundaries.append({'pid': row['pid'], 'sheet': row['sheet'], 'row': row['row'], 'boundary': i, 'before': before, 'after': after, 'disposition': 'source_empty_visual_tail_preserved' if empty_tail else 'line_start_end_prohibition_pass'})
    assert len(corpus) == 35268
    assert observed_overrides == set(overrides)
    assert observed_wording == set(wording)
    assert not all_issues, all_issues[:20]
    assert len(rich_samples) == 64
    punctuation_candidates.sort(key=lambda r: hashlib.sha256(f"{r['pid']}:{r['sheet']}:{r['row']}".encode()).digest())
    punctuation_samples = punctuation_candidates[:273]
    for item in punctuation_samples:
        item['disposition'] = 'source_line_count_punctuation_boundary_and_native_width_checked'
    jsonl(HERE / 'punctuation_samples.jsonl', punctuation_samples)
    jsonl(HERE / 'rich_window_samples.jsonl', rich_samples + list(window_samples.values()))
    jsonl(HERE / 'all_line_metrics.jsonl', line_metrics)
    js(HERE / 'boundary_issues.json', all_issues)
    js(HERE / 'evidence.json', {'status': 'PASS_semantic_review_static', 'phrase_rows_reviewed': len(phrase_reviews), 'phrase_rows_changed': len(overrides), 'phrase_rows_retained': len(phrase_reviews) - len(overrides), 'phrase_boundaries_reviewed': sum((r['kinds'].count('phrase') for r in current_phrase)), 'all_boundaries_in_phrase_rows_reviewed': sum((len(r['kinds']) for r in current_phrase)), 'wording_overrides': len(wording), 'wording_overrides_sha256': sha(HERE / 'wording_overrides.jsonl'), 'overrides_sha256': sha(HERE / 'overrides.jsonl'), 'punctuation_sample_rows': len(punctuation_samples), 'rich_rows_reviewed': len(rich_samples), 'window_profiles_sampled': len(window_samples), 'corpus_entries': len(corpus), 'corpus_line_count_macro_punctuation_check': 'PASS', 'corpus_boundary_issues': 0, 'corpus_native_width_check': 'PASS', 'corpus_counts': dict(counts), 'width_basis': 'font_layout/geometry.json and Medium advances_30; reflow_story.atom_widths with native orthographic baseSize*.01 spacing independent of rich current size, relative size=base+n, fixed ruby12 raw preferredWidth expansion threshold; selection profile uses its original23 bold geometry', 'wording_glyph_additions': (HERE / 'wording_extra_glyphs.txt').read_text(encoding='utf8'), 'defaults_from': 'native_ui Param.csv exact Chinese defaultName_Japanese/defaultFamilyName_Japanese', 'source_hashes': source_hashes, 'merge_simulation': f'phrase overrides applied first; {len(wording)} source-context wording corrections applied second exactly as finalize_story.py', 'full_manual_phrase_row_reading': True, 'all_rich_rows_reading': True, 'runtime_tested': False, 'source_and_shared_outputs_modified': False})
    assert source_hashes == {name: sha(ROOT / name) for name in source_hashes}
    print(json.dumps({'status': 'PASS_semantic_review_static', 'entries': len(corpus), 'phrase_reviewed': len(phrase_reviews), 'changed': len(overrides), 'retained': len(phrase_reviews) - len(overrides), 'wording': len(wording), 'rich': len(rich_samples), 'punctuation_samples': len(punctuation_samples), 'windows': len(window_samples), 'boundary_issues': len(all_issues)}, ensure_ascii=False))
if __name__ == '__main__':
    main()
