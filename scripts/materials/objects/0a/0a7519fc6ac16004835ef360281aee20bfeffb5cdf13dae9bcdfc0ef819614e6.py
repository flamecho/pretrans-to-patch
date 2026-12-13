"""Independently check the append-only final fonts and every actual target row.

Only this script's new report is written.  No status-based row filtering or
source/target zip is used: every actual target line is measured independently.
"""
from __future__ import annotations
import _ptp_source_config_664804aeb3 as _ptp_config
import hashlib
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
ROOT = WORK / 'production_fonts_20261204_r6'
BASE = WORK / 'production_fonts_20261204_r5'
CORPUS = AUDIT / 'production_font_corpus_20261204_r3.json'
OUTPUT = AUDIT / 'final_visible_fonts_layout_validation_20261204_r6.json'
sys.path.insert(0, _ptp_config.value('input_17849d0ee5'))
from PIL import Image
import native_layout_deep_readonly_20261204 as native

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

class Font:

    def __init__(self, directory, name):
        self.root = directory / name / 'readback'
        self.name = name
        self.path = self.root / f'{name}.json'
        self.data = read(self.path)
        self.code = self.data['code']
        self.resources = read(self.root / f'{name}.resx.json')['Resources']
        self.pages = {}
        self.boxes = {}

    def page(self, i):
        if i not in self.pages:
            source = self.data['source'][i]
            rid = source['pixel'].removeprefix('#resource#')
            image = Image.open(self.root / self.resources[rid]).convert('RGBA')
            assert image.size == (source['width'], source['height'])
            self.pages[i] = image
        return self.pages[i]

    def bbox(self, char):
        if char not in self.boxes:
            g = self.code[char]
            values = [float(g[k]) for k in ('id', 'x', 'y', 'w', 'h')]
            assert values[0].is_integer() and values[1].is_integer() and values[2].is_integer(), (self.name, char, values)
            i = int(values[0])
            x, y, w, h = values[1:]
            image = self.page(i)
            assert 0 <= x <= x + w <= image.width
            assert 0 <= y <= y + h <= image.height
            self.boxes[char] = image.getchannel('A').crop((int(x), int(y), math.ceil(x + w), math.ceil(y + h))).getbbox()
        return self.boxes[char]

def main():
    assert not OUTPUT.exists(), 'Preserve the existing independent audit'
    checkpoint = read(ROOT / 'build_checkpoint.json')
    assert checkpoint['status'] == 'PASS' and checkpoint['completed_count'] == 36
    assert checkpoint['required_corpus_sha256'] == sha(CORPUS)
    corpus = read(CORPUS)
    required = set(corpus['required_characters'])
    assert len(required) == corpus['required_character_count'] == 3242
    added = set(corpus['new_characters'])
    assert added == set('劫泞腴诵醺黝')
    old_required = set(read(AUDIT / 'production_font_corpus_20261204_r2.json')['required_characters'])
    fonts, resources, total_preserved = ({}, [], 0)
    replaced_prior_unused = []
    for entry in checkpoint['resources']:
        name = entry['resource']
        assert sha(entry['psb']) == entry['sha256']
        before, after = (Font(BASE, name), Font(ROOT, name))
        assert after.data['spec'] == 'psp' and required <= set(after.code)
        assert {k: v for k, v in before.data.items() if k not in ('code', 'source')} == {k: v for k, v in after.data.items() if k not in ('code', 'source')}
        assert set(after.code) == set(before.code) | added
        for char, mapping in before.code.items():
            if char in added:
                assert char not in old_required
                replaced_prior_unused.append({'resource': name, 'character': char, 'original_mapping': mapping, 'new_mapping': after.code[char]})
                continue
            assert after.code[char] == mapping, (name, char, 'prior metric drift')
        assert len(after.data['source']) == len(before.data['source']) + 1
        assert after.data['source'][:-1] == before.data['source']
        for page_index in range(len(before.data['source'])):
            a, b = (before.page(page_index), after.page(page_index))
            assert a.size == b.size and a.tobytes() == b.tobytes(), (name, page_index, 'prior pixel drift')
        visible_count = 0
        for char in sorted(required, key=ord):
            bbox = after.bbox(char)
            if not char.isspace():
                assert bbox is not None, (name, char, 'required blank glyph')
                visible_count += 1
        new_metrics = {}
        for char in sorted(added, key=ord):
            g = after.code[char]
            assert int(g['id']) == len(before.data['source'])
            new_metrics[char] = {'metrics': g, 'alpha_bbox': after.bbox(char)}
        resources.append({'resource': name, 'compiled_sha256': entry['sha256'], 'readback_json_sha256': sha(after.path), 'required_lookups': len(required), 'nonblank_required_glyphs': visible_count, 'prior_mappings_exact': len(set(before.code) - added), 'prior_required_mappings_exact': len(old_required), 'prior_atlas_pages_pixel_exact': len(before.data['source']), 'new_glyphs': new_metrics, 'missing_or_empty_glyphs': 0, 'atlas_boundary_failures': 0})
        total_preserved += len(set(before.code) - added)
        fonts[name] = after
        print(f'VERIFIED {len(resources)}/36 {name}', flush=True)
    actual = [fonts[f'textfont{slot}_16_{variant}'] for slot in range(6) for variant in (0, 1)]
    protected = re.compile('\\$[A-Za-z_][A-Za-z0-9_.]*;|%[A-Za-z]|\\{[^{}]+\\}|<[^<>]+>|\\\\[A-Za-z]+')
    unresolved_controls = Counter()

    def expand(text):
        text = text.replace('$cf.playerName;', '彩雪')
        leftovers = protected.findall(text)
        unresolved_controls.update(leftovers)
        assert not leftovers, ('Unmodelled formatting controls', leftovers)
        return ''.join((c for c in text if ord(c) >= 32))

    def widths(text, scale=1):
        text = expand(text)
        return [sum((float(font.code[c]['width']) for c in text)) * scale for font in actual]
    surfaces = {}
    failures = []

    def check(label, items, width_of, scale=1, height_of=None, pitch=None):
        row_count, page_max, width_max = (0, 0, 0)
        measured = []
        for item in items:
            lines = item['target'].split('\n')
            page_max = max(page_max, len(lines))
            limit = width_of(item) if callable(width_of) else width_of
            row_widths = []
            for row_no, line in enumerate(lines):
                values = widths(line, scale)
                maximum = max(values)
                row_widths.append(maximum)
                width_max = max(width_max, maximum)
                row_count += 1
                if maximum > limit + 1e-06:
                    failures.append({'surface': label, 'location': item.get('location'), 'row': row_no + 1, 'line': line, 'width': maximum, 'limit': limit})
            if height_of is not None:
                height = height_of(item) if callable(height_of) else height_of
                bottom = (len(lines) - 1) * pitch + 16 * scale
                if bottom > height + 1e-06:
                    failures.append({'surface': label, 'location': item.get('location'), 'bottom': bottom, 'height': height})
            measured.append({'location': item.get('location'), 'lines': len(lines), 'widths': row_widths})
        surfaces[label] = {'items': len(items), 'actual_target_rows_checked': row_count, 'all_12_font_conditions_checked': True, 'maximum_rows': page_max, 'maximum_line_width': width_max, 'measurements': measured}
    paths = {'story': AUDIT / 'story_soft_wrap_plan_20261204_r6.json', 'dictionary': AUDIT / 'dictionary_definition_layout_review_20261204_r2.json', 'replay': AUDIT / 'replay_translation_proposals_wrapreviewed_20261204_r4.json', 'outlines': AUDIT / 'outline_translation_field_proposals_20261204.json', 'names': AUDIT / 'nameplate_display_field_proposals_20261204_r2.json', 'choice_audit': AUDIT / 'choice_ui_geometry_readonly_20261204.json'}
    story = read(paths['story'])
    assert len(story['items']) == 30504
    ids = {x['location'] for x in story['items']}
    assert len(ids) == 30504
    body = [x for x in story['items'] if re.fullmatch('([^:]+):(.+):texts\\[(\\d+)\\]', x['location'])]
    choices = [x for x in story['items'] if re.fullmatch('([^:]+):(.+):selects\\[(\\d+)\\]', x['location'])]
    assert len(body) == 29903 and len(choices) == 601
    for item in story['items']:
        assert item['target'].replace('\n', '') == item['target_baseline']
    check('story', body, lambda x: x['width_limit'], height_of=lambda x: x['height'], pitch=24)
    choice_evidence = read(paths['choice_audit'])
    ordinary_ids = {x['selector'] for x in choice_evidence['ordinary_choices']}
    map_ids = {x['selector'] for x in choice_evidence['map_internal_keys']}
    assert len(ordinary_ids) == 264 and len(map_ids) == 337
    assert not ordinary_ids & map_ids
    assert ordinary_ids | map_ids == {x['location'] for x in choices}
    check('ordinary_choices', [x for x in choices if x['location'] in ordinary_ids], 354)
    outlines = read(paths['outlines'])['items']
    assert len(outlines) == 374
    for item in outlines:
        assert item['target'].replace('\n', '') == item['target_baseline']
        assert len(item['target'].split('\n')) <= 3
    check('outlines', outlines, 400, height_of=72, pitch=24)
    names = read(paths['names'])
    static_names = names['items'] + names['no_edit_visible_coverage']
    assert len(static_names) == 10399 and names['dynamic_player_occurrences_preserved'] == 5823
    check('nameplates_static', static_names, 160)
    dictionary = read(paths['dictionary'])['items']
    replay = [x for x in read(paths['replay'])['items'] if x['surface'] == 'replay_summary_synopsis']
    assert len(dictionary) == 319 and len(replay) == 134
    check('dictionary', dictionary, 272)
    check('replay', replay, 120, scale=15 / 16)
    native.FONT_ROOT = ROOT
    native_fonts = [native.Font(slot, variant) for slot in range(6) for variant in (0, 1)]
    native_dict = native.measure_surface('dictionary', [{'index': x['index'], 'target': x['target']} for x in dictionary], 272, 128, 1, native_fonts)
    native_replay = native.measure_surface('replay', [{'index': i, 'target': x['target']} for i, x in enumerate(replay)], 120, 200, 15 / 16, native_fonts)
    for measured in [native_dict, native_replay]:
        assert measured['counts'].get('advance_overflow_lines', 0) == 0
        assert measured['counts'].get('logical_height_overflow_lines', 0) == 0
        assert measured['variant_results']['0']['all_ink_inside_local_rect']
        assert measured['variant_results']['0']['counts']['quad_outside_rect_occurrences'] == 0
    prior_native_path = AUDIT / 'native_layout_deep_readonly_20261204.json'
    prior_native = read(prior_native_path)
    assert sha(native.ELF) == prior_native['native_evidence']['source_sha256']
    assert prior_native['native_evidence']['assertion_count'] == 121
    report = {'date': '2026-12-04', 'status': 'PASS' if not failures else 'LAYOUT_FAILURES', 'runtime_tested': False, 'font_root': str(ROOT), 'baseline': str(BASE), 'corpus_sha256': sha(CORPUS), 'native_resources': 36, 'required_characters': len(required), 'required_lookup_checks': 36 * len(required), 'old_mapping_records_exact': total_preserved, 'prior_unused_japanese_mapping_refreshes': replaced_prior_unused, 'prior_required_glyph_metrics_and_pixels_unchanged': 36 * len(old_required), 'prior_atlas_pixel_changes': 0, 'new_characters': ''.join(sorted(added, key=ord)), 'resource_results': resources, 'input_sha256': {str(p): sha(p) for p in paths.values()}, 'surfaces': surfaces, 'map_keys_excluded_from_text_layout': 337, 'dynamic_name_default_expansion': '彩雪; arbitrary player-entered names remain a runtime limitation', 'unmodelled_controls': dict(unresolved_controls), 'layout_failures': failures, 'native_evidence_reused': {'path': str(prior_native_path), 'sha256': sha(prior_native_path), 'whole_elf_hash_unchanged': True, 'instruction_assertions': 121}, 'native_dictionary_geometry': native_dict, 'native_replay_geometry': native_replay, 'limits': ['Static native metrics/atlas verification only; no game/emulator launch.', 'Inactive menu variant1 may extend alpha 1px beyond local bounds, as in the accepted r5. It is diagnostic; actual menu open forces variant0.', 'Choice354px is the conservative outer strip boundary; decorative interior inset and arbitrary player-name extremes are not claimed runtime-verified.'], 'script_sha256': sha(__file__)}
    with OUTPUT.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
    verified = read(OUTPUT)
    assert verified['status'] == report['status']
    print(json.dumps({'output': str(OUTPUT), 'sha256': sha(OUTPUT), 'status': report['status'], 'native_resources': 36, 'required_lookup_checks': report['required_lookup_checks'], 'surfaces': {k: {kk: vv for kk, vv in v.items() if kk != 'measurements'} for k, v in surfaces.items()}, 'layout_failures': failures}, ensure_ascii=False, indent=2))
    if failures:
        raise SystemExit(2)
if __name__ == '__main__':
    main()
