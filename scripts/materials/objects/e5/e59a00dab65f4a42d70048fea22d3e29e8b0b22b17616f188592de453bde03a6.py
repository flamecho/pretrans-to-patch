"""Independently inspect rebuilt literal content, row budgets and actual FFU ink."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import hashlib
import json
import re
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'dependencies'), _ptp_config.value('input_ea8fbee0a6'), _ptp_config.value('input_69ab1f984a')]
from make_font_preview import REPORT, SAMPLE
import _lib
_lib.__path__.append(_ptp_config.value('input_8293b46cdb'))
import numpy as np
from inventory_text import CJK, CONTROL, fields, layout, u
from page_inventory import pages, scalar
from bws_ffu_font import read_uf, utf8key
from stcm_typed_rewrite import verify_soft
from mouju_memo import value, verify_table
from collections import deque

def read_json(path):
    return json.loads(path.read_text('utf-8'))

def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', 'utf-8')

def body_paths(data, commands):
    """Conservative local CFG: return stops; goto chooses only its target."""
    positions = list(commands)
    following = dict(zip(positions, positions[1:] + [None]))
    roots = {positions[0]}
    roots.update((op for op, _, _ in commands.values() if op in commands))
    export, count = (u(data, 32), u(data, 36))
    roots.update((u(data, export + index * 40 + 36) for index in range(count) if u(data, export + index * 40 + 36) in commands))
    queue = deque(((root, 0, 0, ()) for root in roots))
    seen, bad = (set(), [])
    while queue:
        owner, rows, mode, history = queue.popleft()
        key = (owner, rows, mode)
        if key in seen:
            continue
        seen.add(key)
        op, n, size = commands[owner]
        if op == 0:
            continue
        if op == 1244:
            mode = 9 if scalar(data, owner, 0) == 4 else 0
            rows, history = (0, ())
        elif op == 1434:
            mode, rows, history = (9, 0, ())
        elif op == 1435:
            mode, rows, history = (0, 0, ())
        elif op == 1211:
            rows, history = (0, ())
        elif op == 1210 and mode != 9:
            rows += 1
            history += (owner,)
            if rows > 3:
                bad.append({'owner': owner, 'body_rows': history})
                continue
        targets = {u(data, owner + 16 + 12 * index) for index in range(n) if u(data, owner + 12 + 12 * index) == 4294967105 and u(data, owner + 16 + 12 * index) in commands}
        if op != 6 and following[owner] is not None:
            targets.add(following[owner])
        for target in targets:
            queue.append((target, rows, mode, history))
    return bad

def audit(reader=None, image=None, font_reader=None, output=None):
    """reader(archive, member) may read directly from reopened release archives."""

    def current(archive, member):
        if reader is not None:
            return reader(archive, member)
        path = WORK / 'final/members' / archive / member
        return path.read_bytes() if path.exists() else (WORK / 'baseline/members' / archive / member).read_bytes()
    fonts = {}
    metadata = read_json(WORK / 'final/font_report.json')
    for name in metadata['fonts']:
        blob = font_reader(name) if font_reader else (WORK / 'final/fonts' / name).read_bytes()
        assert hashlib.sha256(blob).hexdigest() == metadata['fonts'][name]['sha256']
        fonts[name] = read_uf(blob)
    face = fonts['msgfont.ffu']

    @lru_cache(maxsize=None)
    def metrics(char):
        width, height, packed = face.glyphs[face.mapping[utf8key(char)]]
        values = np.frombuffer(packed, dtype=np.uint8)
        indices = np.stack((values >> 4, values & 15), axis=1).reshape(height, -1)[:, :width]
        alpha = np.array([face.prefix[11 + 4 * i] for i in range(16)])
        columns = np.nonzero(alpha[indices])[1]
        right = int(columns.max()) + 1 if len(columns) else 0
        return (width * 39 / 106, right * 39 / 106)

    def visible(text):
        return CONTROL.sub('', re.sub('#Name\\[[12]\\]', '国' * 6, text).replace('**', '国' * 6))

    def ink(text):
        cursor = edge = 0.0
        for char in visible(text):
            advance, right = metrics(char)
            edge = max(edge, cursor + right)
            cursor += advance
        return edge
    manifests = {(r['archive'], r['member']): r for r in read_json(WORK / 'final/script_rewrite_manifest.json')}
    plans = {(r['archive'], r['member'], r['slots'][0][0], r['slots'][0][1]): r for r in read_json(WORK / 'layout_plan.json')}
    specials = {(r['archive'], r['member'], r['owner']): r for r in read_json(REPORT / '55处原生放大定位文本核验.json')}
    counts = Counter()
    required = set()
    cumulative = []
    starts = []
    leading_reuse = []
    for archive in ('GAME_01.cpk', 'GAME_02.cpk'):
        base = WORK / 'baseline/members' / archive
        for path in sorted(base.rglob('*')):
            if not path.is_file():
                continue
            source = path.read_bytes()
            if not source.startswith(b'STCM2L'):
                continue
            member = path.relative_to(base).as_posix()
            target = current(archive, member)
            spec = manifests.get((archive, member))
            if spec:
                targets = {int(k): v for k, v in spec['targets'].items()}
                actual, proof = verify_soft(source, target, targets, spec['additions'])
                assert actual == targets
                counts['independently_inverse_verified_changed_scripts'] += 1
                counts['inserted_same_frame_BODY_lines'] += len(spec['additions'])
            else:
                assert target == source
                counts['unchanged_scripts'] += 1
            before, after = (pages(source), pages(target))
            assert len(before) == len(after), (archive, member, len(before), len(after))
            for old, new in zip(before, after, strict=True):
                assert (old['kind'], old['mode']) == (new['kind'], new['mode'])
                oldparts = [slot[3] for slot in old['slots']]
                newparts = [slot[3] for slot in new['slots']]
                assert ''.join(oldparts) == ''.join(newparts), (archive, member, old)
                owner = old['slots'][0][0]
                plan = plans.get((archive, member, owner, old['slots'][0][1]))
                if plan:
                    assert newparts == plan['after']
                    counts['planned_groups_read_back_exact'] += 1
                    if plan.get('reused_leading_blank_rows'):
                        leading_reuse.append({'archive': archive, 'member': member, 'owner': owner, 'rows': plan['reused_leading_blank_rows']})
                nonempty = any((visible(text).strip() for text in oldparts))
                if not nonempty:
                    assert oldparts == newparts
                    continue
                counts['checked_message_groups'] += 1
                if old['mode'] == 9 and old['kind'] == 'body_run':
                    assert len(oldparts) == len(newparts) <= 12
                    width = 870
                    counts['fullscreen_runs_exact_record_count'] += 1
                else:
                    assert len(newparts) <= 3
                    width = 790.8
                special = specials.get((archive, member, owner))
                if special:
                    assert oldparts == newparts and ''.join(newparts) == special['text']
                    assert all((0 <= lo + 0.01 and hi <= 790.8 for lo, hi in special['native_glyph_bounds']))
                    counts['special_native_CPU_verified'] += 1
                else:
                    for text in newparts:
                        assert ink(text) <= width + 0.001, (archive, member, owner, text, ink(text), width)
                        counts['width_checked_rows'] += 1
                for text in newparts:
                    shown = visible(text)
                    if shown and shown[0] in '，。！？；：、」』】》）〕〉)]},.!?;:':
                        starts.append({'archive': archive, 'member': member, 'owner': owner, 'text': text, 'changed': oldparts != newparts})
            commands, refs = layout(target, u(target, 40))
            for owner, (op, n, _) in commands.items():
                for _, _, text in fields(target, owner, n):
                    if CJK.search(text) or (text.isascii() and text.isprintable()):
                        required.update((c for c in CONTROL.sub('', text) if ord(c) >= 32))
            for issue in body_paths(target, commands):
                cumulative.append({'archive': archive, 'member': member, **issue})
            counts['scripts'] += 1
            counts['commands'] += len(commands)
    assert counts['checked_message_groups'] == 40938
    assert counts['special_native_CPU_verified'] == 55
    assert counts['planned_groups_read_back_exact'] == len(plans)
    edits = read_json(WORK / 'final/table_layout_edits.json')
    for key in sorted({(r['archive'], r['file']) for r in edits}):
        archive, member = key
        source = (WORK / 'baseline/members' / archive / member).read_bytes()
        target = current(archive, member)
        selected = [r for r in edits if (r['archive'], r['file']) == key]
        verify_table(source, target, selected)
        for row in selected:
            assert row['source'].replace('\n', '') == row['target'].replace('\n', '') or row['role'] != '日常语音字幕'
            required.update(row['target'].replace('\n', ''))
        counts['inverse_verified_fixed_members'] += 1
    for group in read_json(WORK / 'final/table_layout_groups.json'):
        data = current(group['archive'], group['member'])
        actual = [value(data, at, 72) for at in group['fields']]
        assert actual == group['after'] and ''.join(actual) == ''.join(group['before'])
        assert len(actual) <= group['rows']
        assert all((ink(text) * group['scale'] <= group['width'] + 0.001 for text in actual))
        required.update(''.join(actual))
        counts['fixed_table_groups'] += 1
    voice = current('GAME_02.cpk', 'SCRIPT/31')
    for at in range(8, len(voice), 260):
        text = value(voice, at + 2, 256)
        assert len(text.split('\n')) <= 3
        assert all((ink(line) * 0.82 <= 350 + 0.001 for line in text.split('\n')))
        required.update(text.replace('\n', ''))
        counts['voice_subtitle_fields'] += 1
    image = image or (WORK / 'final/main.patched.flat').read_bytes()
    native = read_json(WORK / 'final/native_supplements.json')
    for row in native['rows']:
        at = int(row['offset'], 16)
        actual = image[at:image.index(0, at)].decode('utf-8')
        assert actual == row['target']
        required.update((c for c in CONTROL.sub('', actual) if ord(c) >= 32))
    for start, count, stride in ((2659124, 46, 184), (3110012, 46, 184)):
        for index in range(count):
            at = start + index * stride
            required.update(image[at:image.index(0, at)].decode('utf-8'))
    required.update(metadata['required_characters'])
    required = {c for c in required if ord(c) >= 32}
    missing = {}
    blank = {}
    for name, font in fonts.items():
        dormant = {row['char'] for row in metadata['fonts'][name]['dormant_retained_originals']}
        assert not required.intersection(dormant), (name, sorted(required.intersection(dormant)))
        missing[name] = [c for c in sorted(required) if utf8key(c) not in font.mapping]
        blank[name] = []
        alphas = np.array([font.prefix[11 + 4 * index] for index in range(16)])
        for char in sorted(required):
            if char.isspace() or utf8key(char) not in font.mapping:
                continue
            _, _, packed = font.glyphs[font.mapping[utf8key(char)]]
            values = np.frombuffer(packed, dtype=np.uint8)
            if not np.any(alphas[values >> 4]) and (not np.any(alphas[values & 15])):
                blank[name].append(char)
    report = {'counts': dict(counts), 'collected_final_required_characters': len(required), 'required_characters': ''.join(sorted(required)), 'missing_glyphs': missing, 'blank_required_glyphs': blank, 'aggregate_BODY_over_three_before_WAIT': cumulative, 'punctuation_line_start_candidates': starts, 'reused_leading_blank_rows': leading_reuse, 'flattened_raw_text_and_all_controls_exact': True, 'runtime_tested': False}
    save(output or REPORT / '最终资源独立排版核验.json', report)
    assert not any(missing.values()), missing
    assert not any(blank.values()), blank
    assert not cumulative, cumulative[:5]
    assert not [row for row in starts if row['changed']], starts[:5]
    print({**dict(counts), 'required_chars': len(required), 'body_cumulative_issues': len(cumulative), 'punctuation_candidates': len(starts)}, flush=True)
    return report
if __name__ == '__main__':
    audit()
