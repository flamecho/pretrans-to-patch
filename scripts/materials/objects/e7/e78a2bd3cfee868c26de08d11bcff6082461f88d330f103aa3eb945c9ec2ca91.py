"""Verify FD-only width and every supplemental story field from the delivered package."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
import json
import math
from pathlib import Path
import re
import zipfile
from build_ghp_repair import FD_MARKER, MARKER, PREFIX, WORK, message_marker, sha
from ghp_native_renderer import Renderer
import verify_ghp_repair as verifier
PREVIOUS = WORK / 'repair_v0.2.4'
OUT = WORK / 'repair_v0.2.5'
CASES = (('body', 362636, 48, 30, -4, -4), ('log', 302916, 48, 0, -4, -4), ('novel', 199796, 41, 0, -13, -20), ('log', 302916, 41, 0, -4, -5))

def load(directory, filename):
    return json.loads((directory / filename).read_text('utf-8'))

def inspect_fields(summary):
    before = load(PREVIOUS, 'script_proof.json')
    after = load(OUT, 'script_proof.json')
    assert set(before) == set(after)
    expected = dict()
    counts = Counter()
    for row in load(OUT, 'messages.json'):
        file, field = (row['file'], str(row['source_field']))
        if file.startswith('STORY_02/'):
            expected[file, field] = (MARKER + row['text'], FD_MARKER + row['text'])
            counts['fd_story_messages'] += 1
    supplements = load(OUT, 'supplements.json')
    assert supplements == load(PREVIOUS, 'supplements.json')
    for row in supplements:
        if row['role'] == 'omitted_text':
            file, field, text = (row['file'], str(row['field']), row['translation'])
            assert (file, field) not in expected
            expected[file, field] = (text, message_marker(file, True) + text)
            key = 'supplemented_body_fd' if file.startswith('STORY_02/') else 'supplemented_body_main'
            counts[key] += 1
    differences = set()
    for file, old in before.items():
        new = after[file]
        assert old['targets'].keys() == new['targets'].keys()
        for key in ('noops', 'source_sha256', 'commands', 'references', 'output_references'):
            assert old[key] == new[key]
        for field, text in old['targets'].items():
            revised = new['targets'][field]
            if revised != text:
                assert (text, revised) == expected[file, field]
                differences.add((file, field))
    assert differences == set(expected)
    counts['revised_scripts'] = len({file for file, field in differences})
    assert dict(counts) == summary['fd_layout']
    return ([row for row in supplements if row['role'] == 'omitted_text'], dict(counts))

def main():
    summary = load(OUT, 'build_summary.json')
    supplements, counts = inspect_fields(summary)
    assert sha(Path(summary['archive']).read_bytes()) == summary['archive_sha256']
    verifier.EXEFS_PREFIX = 'atmosphere/exefs_patches/GHP_zh_025/'
    with zipfile.ZipFile(summary['archive']) as archive:
        path = verifier.EXEFS_PREFIX + summary['native']['build_id'] + '.ips'
        image, _ = verifier.ips_image(archive.read(path), path, summary['native'])
        with zipfile.ZipFile(load(PREVIOUS, 'build_summary.json')['archive']) as previous:
            assert archive.read(PREFIX + 'SYSTEM.CPK') == previous.read(PREFIX + 'SYSTEM.CPK')
    fonts = {name: (OUT / 'fonts' / (name + '.ffu')).read_bytes() for name in ('advfont', 'sysfont')}
    before = Renderer((PREVIOUS / 'native/main.patched.flat').read_bytes(), fonts)
    after = Renderer(image, fonts)
    width_checks = []
    for mode, call, size, padding, spacing, line_spacing in CASES:
        options = dict(call_site=call, font_size=size, padding=padding, spacing=spacing, line_spacing=line_spacing)
        fixture = '中' * 100
        previous = before.render('#Color[3]' + MARKER + fixture, **options)
        main = after.render('#Color[3]' + MARKER + fixture, **options)
        fd = after.render('#Color[3]' + FD_MARKER + fixture, **options)
        assert main == previous
        assert after.render(FD_MARKER + '#Color[3]' + fixture, **options)['placements'] == fd['placements']
        main_width = main['flag'] >> 16 & 32767
        fd_width = fd['flag'] >> 16 & 32767
        assert fd_width - main_width == math.ceil(2 * 83 * size / 99)
        assert len(fd['lines'][0]['text']) == len(main['lines'][0]['text']) + 2
        assert all((line['right'] <= fd_width + 0.02 for line in fd['lines']))
        assert ''.join((line['text'] for line in fd['lines'])) == fixture
        width_checks.append(dict(mode=mode, font_size=size, old_width=main_width, fd_width=fd_width))
    exam = {}
    for row in supplements:
        text = row['translation']
        expected = re.sub('#[A-Za-z_0-9]+\\[[^\\]]*\\]|#n', '', text)
        marker = message_marker(row['file'], True)
        for mode, call, size, padding, spacing, line_spacing in CASES[:3]:
            options = dict(call_site=call, font_size=size, padding=padding, spacing=spacing, line_spacing=line_spacing)
            result = after.render(marker + text, **options)
            assert result['flag'] & 2147483648
            assert ''.join((line['text'] for line in result['lines'])) == expected, (row, mode)
            assert all((line['right'] <= (result['flag'] >> 16 & 32767) + 0.02 for line in result['lines']))
            if (row['file'], row['field']) == ('STORY_02/SCRIPT/100.DAT', 217092):
                old = before.render(text, **options)
                assert not old['flag'] & 2147483648
                assert len(old['lines']) == len(result['lines']) == 1
                assert old['placements'][2]['y'] == result['placements'][2]['y']
                old_step, new_step = (entry['placements'][3]['x'] - entry['placements'][2]['x'] for entry in (old, result))
                assert abs(new_step - old_step - (6 - spacing) * size / 99) < 0.002
                exam[mode] = dict(text=text, before_step=old_step, after_step=new_step)
    assert set(exam) == {'body', 'log', 'novel'}
    report = dict(status='native_fd_layout_pass', version=summary['version'], archive_sha256=summary['archive_sha256'], fields=counts, widths=width_checks, exam_heading=exam, supplemental_render_cases=len(supplements) * 3, runtime_tested=False)
    (OUT / 'fd_verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
