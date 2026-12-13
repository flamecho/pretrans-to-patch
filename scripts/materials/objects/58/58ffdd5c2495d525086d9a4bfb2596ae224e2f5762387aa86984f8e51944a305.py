"""Reflow only source explicit visual breaks against proven TMP geometry."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_dd3699d310 as _ptp_config
import collections
import hashlib
import json
import math
import re
import sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent / 'wrap_deps')]
from source_inventory import ROOT, SKILL
sys.path.insert(0, str(SKILL / 'pretrans-to-patch/scripts'))
import jieba
from text_contract import SOFT, macro_counts, read_rows
OPEN = set('「『（([【《〈“‘〔〖〘')
CLOSE = set('」』）)]】》〉”’〕〗〙，。、！？：；,.!?;:%％…')
PREFIX = set(_ptp_config.value('text_data_8d3d04d851').split())
SUFFIX = set('的 地 得 了 着 过 吗 呢 吧 啊 呀 哦 啦 嘛 喔 耶 哟 而已 似的 的话'.split())
TERMS = set(_ptp_config.value('text_data_c41299c125').split())
for name in list(TERMS):
    TERMS.update((name + s for s in ('君', '小姐', '先生', '前辈', '学长', '学姐')))
for word in TERMS:
    jieba.add_word(word, 1000000)
RUBY = re.compile('<ruby=([^<>]+)>(.*?)</ruby>', re.S)
TOKEN = re.compile("<ruby=[^<>]+>.*?</ruby>|<param=[^<>]+>|<[^<>]+>|[A-Za-z0-9_]+(?:[ .\\'’\\-][A-Za-z0-9_]+)*|[\\u3400-\\u4dbf\\u4e00-\\u9fff]+|……|——|――|.", re.S)
TAG = re.compile('<[^<>]+>')
DEFAULTS = {}
RUBY_SIZE = 12.0
RUBY_HORIZONTAL_SCALE = 1.0

def visible(raw):
    return display(raw)

def tokens(text):
    result = []
    for m in TOKEN.finditer(text):
        t = m.group()
        if re.fullmatch('[\\u3400-\\u4dbf\\u4e00-\\u9fff]+', t):
            result.extend(jieba.cut(t, HMM=False))
        else:
            result.append(t)
    assert ''.join(result) == text
    return result

def display(s):
    s = re.sub('<param=(name|familyName)>', lambda m: DEFAULTS[m[1]], s)
    return TAG.sub('', s)

def boundary(atoms, i):
    before = display(''.join(atoms[:i])).rstrip()
    after = display(''.join(atoms[i:])).lstrip()
    if not before or not after or before[-1] in OPEN or (after[0] in CLOSE):
        return None
    if atoms[i - 1].startswith('<') and (not atoms[i - 1].startswith(('<ruby=', '<param='))):
        if not atoms[i - 1].startswith('</'):
            return None
    left_word = next((a for a in reversed(atoms[:i]) if display(a).strip()), '')
    right_word = next((a for a in atoms[i:] if display(a).strip()), '')
    if left_word in PREFIX or right_word in SUFFIX:
        return None
    tail = before.rstrip('」』）)]】》〉”’')
    if tail.endswith(('。', '！', '？', '!', '?')):
        return ((0, 0, 0), 'sentence')
    if tail.endswith(('，', '、', ',', '；', ';', '：', ':')):
        return ((0, 1, 0), 'clause')
    if tail.endswith(('……', '——', '――')):
        return ((0, 2, 0), 'pause')
    penalty = 0
    if right_word in PREFIX:
        penalty -= 1
    if before.endswith(('我', '你', '他', '她', '它', '我们', '你们', '他们', '自己')):
        penalty += 3
    if after.startswith(('是', '有', '要', '想', '能', '会', '在', '让', '把', '被')):
        penalty += 2
    return ((1, 0, penalty), 'phrase')

def atom_widths(atoms, profile, advance):
    size = profile['font_size']
    base = size
    ortho = 1.0 if profile['is_orthographic'] else 0.1
    bold_spacing = 7.0 if profile['font_style'] & 1 else 0.0
    spacing = (profile['char_spacing'] + bold_spacing) * base * 0.01
    result = []
    for a in atoms:
        if a.startswith('<size='):
            value = re.fullmatch('<size=([+-]?[0-9.]+)>', a)[1]
            size = base + float(value) if value.startswith(('+', '-')) else float(value)
            result.append(0)
        elif a == '</size>':
            size = base
            result.append(0)
        else:
            text = display(a)
            widths = [0.0 if c in '\u200b\u200c\u200d\ufeff' else advance[c] * size / 30 * ortho for c in text]
            visible_count = sum((c not in '\u200b\u200c\u200d\ufeff' for c in text))
            w = sum(widths) + visible_count * spacing * ortho
            if a.startswith('<ruby='):
                reading = re.match('<ruby=([^<>]+)>', a)[1]
                reading_width = sum((advance[c] * RUBY_SIZE / 30 * RUBY_HORIZONTAL_SCALE for c in reading))
                w = max(w, reading_width)
            result.append(w)
    return result

def plan(atoms, widths, count, limit):
    n = len(atoms)
    if n < count:
        return None
    prefix = [0.0]
    for w in widths:
        prefix.append(prefix[-1] + w)
    allowed = {i: boundary(atoms, i) for i in range(1, n)}
    states = {0: ((0, 0, 0, 0.0), ())}
    ideal = min(limit, prefix[-1] / count)
    for row in range(count):
        remaining = count - row - 1
        output = {}
        for start, (score, cuts) in states.items():
            ends = range(start + 1, n - remaining + 1) if remaining else (n,)
            for end in ends:
                penalty = allowed[end] if remaining else ((0, 0, 0), 'end')
                if penalty is None:
                    continue
                width = prefix[end] - prefix[start]
                if width <= 0 or width > limit + 0.001:
                    continue
                p = penalty[0]
                candidate = (score[0] + p[0], score[1] + p[1], score[2] + p[2], score[3] + ((width - ideal) / limit) ** 2)
                if end not in output or candidate < output[end][0]:
                    output[end] = (candidate, cuts + (end,))
        states = output
        if not states:
            return None
    ends = states[n][1]
    spans = list(zip((0,) + ends[:-1], ends))
    lines = [''.join(atoms[a:b]) for a, b in spans]
    line_widths = [prefix[b] - prefix[a] for a, b in spans]
    kinds = [allowed[e][1] for e in ends[:-1]]
    return (lines, line_widths, kinds, ends)

def window_states():
    examples = json.loads((ROOT / 'window_command_examples.json').read_text(encoding='utf8'))
    output = collections.defaultdict(list)
    for row in examples:
        if row['cells'][0] in ('InitMessageWindow', 'ChangeMessageWindow'):
            output[row['pid']].append((row['row'], row['cells'][1]))
    return output

def main():
    source = read_rows(ROOT / 'story_intake/story_ledger.jsonl')
    ui = read_rows(ROOT / 'native_ui/ui_ledger.jsonl')
    chapter = json.loads((ROOT / 'native_ui/chapter_parsed.json').read_text('utf8'))
    for row in ui:
        if row['surface'] != 'Param.csv':
            continue
        grid = chapter['grids'][row['grid']]
        header = grid['rows'][grid['header_row']]['cells']
        fields = dict(zip(header, grid['rows'][row['row']]['cells']))
        if fields.get('Label') == 'defaultName_Japanese':
            DEFAULTS['name'] = row['target']
        elif fields.get('Label') == 'defaultFamilyName_Japanese':
            DEFAULTS['familyName'] = row['target']
    assert set(DEFAULTS) == {'name', 'familyName'}
    for row in ui:
        if row['surface'] == 'Character.csv':
            name = TAG.sub('', row['target'])
            if name and all(('㐀' <= c <= '鿿' for c in name)):
                jieba.add_word(name, 1000000)
    geometry = json.loads((ROOT / 'font_layout/geometry.json').read_text(encoding='utf8'))
    profiles = {}
    for comp in geometry['components']:
        if comp['game_object'] == 'MessageText':
            window = next((x for x in comp['chain'] if x.startswith('MessageWindow') and x != 'MessageWindowManager'))
            profiles[window] = comp
    advance = json.loads((ROOT / 'font_layout/advances_30.json').read_text(encoding='utf8'))['Medium']
    transitions = window_states()
    counters = collections.Counter()
    unresolved = []
    review = []
    result = []
    for r in source:
        key = (r['pid'], r['sheet'], r['row'])
        t = r['target']
        assert macro_counts(r['source']) == macro_counts(t), key
        flat = t
        actual_window = 'MessageWindowNormal'
        for row, window in transitions[r['pid']]:
            if row < r['row']:
                actual_window = window
        if r['window']:
            actual_window = r['window']
        profile = next((c for c in geometry['components'] if c['pid'] == 3943 and c['file'] == 'sharedassets1.assets')) if r['cmd'] == 'Selection' else profiles[actual_window]
        count = len(SOFT.split(r['source']))
        atoms = tokens(t)
        widths = atom_widths(atoms, profile, advance)
        if count == 1:
            counters['source_single_line_skipped'] += 1
            line_widths = [sum(widths)]
            if line_widths[0] > profile['usable_width']:
                counters['source_single_line_native_wrap'] += 1
            kinds = []
        elif not display(SOFT.split(r['source'])[-1]).strip():
            pos = len(t)
            while pos and t[:pos].endswith('>'):
                tag = re.search('</[^<>]+>$', t[:pos])
                if not tag:
                    break
                pos = tag.start()
            t = t[:pos] + '\\n' + t[pos:]
            line_widths = [sum(widths), 0.0]
            kinds = ['source_empty_tail']
            assert count == 2
            counters['source_empty_tail_preserved'] += 1
        else:
            solution = plan(atoms, widths, count, profile['usable_width'])
            if solution is None:
                unresolved.append(dict(pid=r['pid'], sheet=r['sheet'], row=r['row'], source=r['source'], flat=flat, window=actual_window, width=profile['usable_width'], required_lines=count, atoms=atoms, total_width=sum(widths)))
                line_widths = [sum(widths)]
                kinds = []
                counters['no_legal_fixed_partition'] += 1
            else:
                lines, line_widths, kinds, cuts = solution
                t = '\\n'.join(lines)
                counters['reflowed'] += 1
                counters.update(('cut_' + k for k in kinds))
                if 'phrase' in kinds:
                    review.append(dict(pid=r['pid'], sheet=r['sheet'], row=r['row'], source=r['source'], target=t, flat=flat, lines=lines, widths=line_widths, kinds=kinds, window=actual_window))
                assert SOFT.sub('', t) == flat, key
                assert len(SOFT.split(t)) == count, key
        counters['window_' + actual_window] += 1
        r.update(target=t, target_flat_rich=flat, layout=dict(window=actual_window, component=profile['pid'], width=profile['usable_width'], size=profile['font_size'], char_spacing=profile['char_spacing'], font_style=profile['font_style'], is_orthographic=profile['is_orthographic'], native_wrap=profile['wrap'], source_lines=count, line_widths=line_widths, cut_kinds=kinds))
        result.append(r)
    out = ROOT / 'story_reflowed.jsonl'
    out.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in result)), encoding='utf8')
    (ROOT / 'wrap_phrase_review.jsonl').write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in review)), encoding='utf8')
    (ROOT / 'wrap_unresolved.json').write_text(json.dumps(unresolved, ensure_ascii=False, indent=2), encoding='utf8')
    report = dict(status='candidate_reflow_needs_review', counts=counters, unresolved=len(unresolved), phrase_rows=len(review), sha256=hashlib.sha256(out.read_bytes()).hexdigest(), width_source='font_layout/geometry.json + advances_30.json + native_formula.json', window_source='source WindowType and preceding Init/ChangeMessageWindow')
    (ROOT / 'wrap_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(json.dumps(report, ensure_ascii=False))
if __name__ == '__main__':
    main()
