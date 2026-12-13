"""Execute exact patched ARM64 text consumers with the final FFU glyphs."""
import _ptp_source_config_4926b2fba5 as _ptp_config
from pathlib import Path
from collections import Counter
import sys, json, re, time, struct, hashlib
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK), _ptp_config.value('input_8a7da5aeee')]
from ghp_native_renderer import Renderer
from semantic_layout import expand, strip_soft, CLOSE, OPEN
from prepare_revision import plain, dump

def main():
    image = (WORK / 'main.revision.flat').read_bytes()
    layout_sha = hashlib.sha256((WORK / 'layout_fields.jsonl').read_bytes()).hexdigest()
    fonts = {k: (WORK / 'fonts' / (k + '.ffu')).read_bytes() for k in ('advfont', 'sysfont')}
    r = Renderer(image, fonts)
    counts = Counter()
    fail = []
    samples = []
    short = []
    maxheight = 0
    with (WORK / 'layout_fields.jsonl').open(encoding='utf-8') as stream:
        rows = [json.loads(l) for l in stream]
    rows = [row for row in rows if '~GH~' in row['layout'] or '~GF~' in row['layout']]
    for i, row in enumerate(rows):
        text = row['layout']
        variants = [False, True] if '#Name[' in text else [False]
        for custom in variants:
            expanded = expand(text, custom)
            expected = plain(expanded)
            cases = [('body', dict()), ('log', dict(call_site=302916, padding=0))]
            if i % 173 == 0 or '#Scale[' in text or '#Pos[' in text:
                cases.append(('novel', dict(call_site=199796, font_size=41, spacing=-13, line_spacing=-20, padding=0)))
            for mode, opts in cases:
                submitted = '#Color[3]' + expanded if mode == 'log' else expanded
                q = r.render(submitted, **opts)
                counts[mode] += 1
                width = q['flag'] >> 16 & 32767
                lines = q['lines']
                problems = []
                if ''.join((x['text'] for x in lines)) != expected:
                    problems.append('visible_text_or_control_mismatch')
                if not q['flag'] & 2147483648:
                    problems.append('marker_not_consumed')
                if any((x['right'] > width + 0.03 for x in lines)):
                    problems.append('horizontal_overflow')
                for a, b in zip(lines, lines[1:]):
                    if a['text'][-1] in OPEN or b['text'][0] in CLOSE:
                        problems.append('punctuation_line_boundary')
                if problems:
                    fail.append({'id': row['id'], 'mode': mode, 'custom_name': custom, 'problems': sorted(set(problems)), 'text': text, 'lines': lines, 'width': width})
                if mode == 'body':
                    counts[str(len(lines)) + '_body_lines'] += 1
                    top = min((p['y'] for p in q['placements']), default=0) - 24
                    bottom = max((p['y'] for p in q['placements']), default=0) + 24
                    maxheight = max(maxheight, bottom - top)
                    if len(lines) > 1 and len(lines[-1]['text']) <= 3:
                        short.append({'id': row['id'], 'custom': custom, 'text': text, 'lines': lines})
                if i % 211 == 0 and mode == 'body' or '#Scale[' in text or '#Pos[' in text:
                    samples.append({'id': row['id'], 'mode': mode, 'custom': custom, 'text': text, 'width': width, 'lines': lines})
        if i % 500 == 0:
            print('native layout', i, '/', len(rows), 'cases', sum((counts[k] for k in ('body', 'log', 'novel'))), 'failures', len(fail), flush=True)
    for call in (669892, 670068, 670220, 673904):
        for text in ('姬乃', '京子', '自定义姓名', '请输入姓名'):
            q = r.render(text, font_size=41, spacing=0, call_site=call)
            assert all((p['color_word'] == 875840767 and p['color_index'] == -1 for p in q['placements']))
            counts['name_entry_solid_fill'] += 1
    dump('native_layout_failures.json', fail)
    dump('native_layout_samples.json', samples)
    dump('short_final_rows.json', short)
    result = {'counts': dict(counts), 'failures': len(fail), 'short_final_rows': len(short), 'max_body_text_height': maxheight, 'consumer': 'actual version-locked ARM64 bytecode in isolated CPU fixture; GPU cache/allocation/libc stubs', 'body_row_pitch': 111 * 48 / 99, 'novel_row_pitch': 95 * 41 / 99, 'height_policy': 'native message box expands from actual text bounds; no new pages or widget coordinate changes', 'layout_fields_sha256': layout_sha, 'font_sha256': {k: hashlib.sha256(v).hexdigest() for k, v in fonts.items()}, 'runtime_tested': False}
    dump('native_layout_verification.json', result)
    print(json.dumps(result, ensure_ascii=False), flush=True)
    if fail:
        raise SystemExit(2)
if __name__ == '__main__':
    main()
