"""Full native page readback after the approved spacing-only revision."""
import _ptp_source_config_b55e1740dd as _ptp_config
from pathlib import Path
from collections import Counter
import hashlib
import json
import sys
WORK = Path(__file__).resolve().parent
OUT = WORK / 'spacing0_v031_20261205'
sys.path[:0] = [str(WORK), _ptp_config.value('input_00c03dfd2d')]
from ghp_native_renderer import Renderer
from semantic_layout import expand, CLOSE, OPEN
from prepare_revision import plain

def sha(data):
    return hashlib.sha256(data).hexdigest()

def dump(name, obj):
    (OUT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def focused_checks(current, fonts):
    previous = Renderer((WORK / 'main.revision.flat').read_bytes(), fonts)
    cases = 0
    for prefix, site in (('~GH~', 362636), ('~GF~', 362636), ('#Color[3]~GH~', 302916), ('#Color[3]~GF~', 302916)):
        for size in (32, 41, 48, 64):
            for spacing in (-13, -4, 0, 2, 6, 12):
                for mode in (0, 1, 2):
                    opts = dict(call_site=site, font_size=size, spacing=spacing, advance_mode=mode)
                    text = prefix + '少女心中充满无限希望'
                    old = previous.render(text, **opts)
                    new = current.render(text, **opts)
                    assert ''.join((p['char'] for p in new['placements'])) == '少女心中充满无限希望'
                    for a, b in zip(old['placements'], new['placements']):
                        assert a['y'] == b['y']
                        assert abs(a['right'] - a['left'] - (b['right'] - b['left'])) < 0.0002
                    if mode == 1 or spacing >= 6:
                        assert old == new
                    elif mode == 2:
                        a, b = new['placements'][:2]
                        step = b['left'] - a['left']
                        expected = (82 + max(0, spacing)) * size / 99
                        assert abs(step - expected) < 0.001, (opts, step, expected)
                    cases += 1
        for text in ('#Color[3]少女心中充满无限希望', '#Pos[20,8]少女心中充满无限希望', '#Scale[1.5]「少女心中充满无限希望！！」'):
            q = current.render(prefix + text, call_site=site)
            assert q['flag'] & 2147483648
            assert ''.join((p['char'] for p in q['placements'])) == plain(text)
            cases += 1
    for text in ('姬乃京子', '是否保存这个数据？', '请输入姓名'):
        for site in (362636, 302916):
            assert current.render(text, call_site=site) == previous.render(text, call_site=site)
            cases += 1
    tables = json.loads((WORK / 'reviewed_gbnl_translations.json').read_text(encoding='utf-8'))
    for row in tables:
        text = row['translation']
        opts = dict(font_index=1, font_size=41, spacing=-13, line_spacing=-5, padding=0, call_site=310796)
        assert current.render(text, **opts) == previous.render(text, **opts)
        cases += 1
    return cases

def main():
    manifest = json.loads((OUT / 'spacing_change_manifest.json').read_text(encoding='utf-8'))
    for name, expected in manifest['frozen_inputs'].items():
        assert sha((WORK / name).read_bytes()) == expected
    image = (OUT / 'main.spacing0.flat').read_bytes()
    assert sha(image) == manifest['candidate_image_sha256']
    fonts = {label: (WORK / 'fonts' / (label + '.ffu')).read_bytes() for label in ('advfont', 'sysfont')}
    renderer = Renderer(image, fonts)
    counts = Counter()
    counts['focused_regressions'] = focused_checks(renderer, fonts)
    print('focused checks PASS', counts['focused_regressions'], flush=True)
    failures, short, samples = ([], [], [])
    with (WORK / 'layout_fields.jsonl').open(encoding='utf-8') as f:
        rows = [json.loads(line) for line in f]
    rows = [r for r in rows if '~GH~' in r['layout'] or '~GF~' in r['layout']]
    for index, row in enumerate(rows):
        text = row['layout']
        for custom in [False, True] if '#Name[' in text else [False]:
            expanded = expand(text, custom)
            expected = plain(expanded)
            modes = [('body', {}), ('log', {'call_site': 302916, 'padding': 0})]
            if index % 173 == 0 or '#Scale[' in text or '#Pos[' in text:
                modes.append(('novel', {'call_site': 199796, 'font_size': 41, 'spacing': -13, 'line_spacing': -20, 'padding': 0}))
            for mode, opts in modes:
                result = renderer.render(('#Color[3]' if mode == 'log' else '') + expanded, **opts)
                counts[mode] += 1
                width = result['flag'] >> 16 & 32767
                lines = result['lines']
                problems = []
                if ''.join((line['text'] for line in lines)) != expected:
                    problems.append('visible_text_or_control_mismatch')
                if not result['flag'] & 2147483648:
                    problems.append('marker_not_consumed')
                if any((line['right'] > width + 0.03 for line in lines)):
                    problems.append('horizontal_overflow')
                for a, b in zip(lines, lines[1:]):
                    if a['text'][-1] in OPEN or b['text'][0] in CLOSE:
                        problems.append('punctuation_line_boundary')
                if problems:
                    failures.append({'id': row['id'], 'mode': mode, 'custom': custom, 'problems': sorted(set(problems)), 'text': text, 'lines': lines, 'width': width})
                if mode == 'body':
                    counts[str(len(lines)) + '_body_lines'] += 1
                    if len(lines) > 1 and len(lines[-1]['text']) <= 3:
                        short.append({'id': row['id'], 'custom': custom, 'text': text, 'lines': lines})
                if index % 211 == 0 and mode == 'body' or '#Scale[' in text or '#Pos[' in text:
                    samples.append({'id': row['id'], 'mode': mode, 'custom': custom, 'lines': lines})
        if index % 500 == 0:
            print('spacing0 native layout', index, '/', len(rows), 'failures', len(failures), flush=True)
    for site in (669892, 670068, 670220, 673904):
        for text in ('姬乃', '京子', '自定义姓名', '请输入姓名'):
            result = renderer.render(text, font_size=41, spacing=0, call_site=site)
            assert all((p['color_word'] == 875840767 and p['color_index'] == -1 for p in result['placements']))
            counts['name_entry_solid_fill'] += 1
    report = {'status': 'PASS' if not failures else 'FAIL', 'counts': dict(counts), 'evaluated_pages': len(rows), 'failures': len(failures), 'short_final_rows': len(short), 'candidate_image_sha256': sha(image), 'font_sha256': {k: sha(v) for k, v in fonts.items()}, 'layout_fields_sha256': sha((WORK / 'layout_fields.jsonl').read_bytes()), 'spacing': 0, 'wording_and_soft_breaks_unchanged': True, 'runtime_tested': False, 'consumer': 'Actual version-locked ARM64 isolated CPU fixture; not game/GPU execution'}
    dump('native_layout_failures.json', failures)
    dump('native_layout_samples.json', samples)
    dump('short_final_rows.json', short)
    dump('native_layout_verification.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
    if failures:
        raise SystemExit(2)
if __name__ == '__main__':
    main()
