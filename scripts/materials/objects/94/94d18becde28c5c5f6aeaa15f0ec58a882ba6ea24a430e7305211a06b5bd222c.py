"""Lossless semantic line planning; resource writing is a separate phase.

The original game does not expose a hard text clip width here. The reference
uses its 960x544 script canvas and the ordinary window's traced text origin;
the opposite inset is mirrored for this static candidate. This is an explicit
candidate policy, not a claim that 872 is a retail auto-wrap threshold.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from project import *
from font_format import read_font, utf8key
import jieba
from functools import lru_cache
FONT = read_font((WORK / 'fonts_final/advfont.ffu').read_bytes())
assert all((g['height'] == 80 for g in FONT['glyphs']))
WIDTH = 872.0
SIZE = 35
SPACING = -10
MAX_ROWS = 4
PRIMARY = set('，。！？!?、,')
SECONDARY = set('；：;:')
FORBID_START = set('，。！？!?、,；：;:）)]}」』》〉】〗〕”’…‥—―ー～〜')
FORBID_END = set('（([{「『《〈【〖〔“‘')
ATOMS = re.compile('#[A-Za-z]+\\[[^\\]]*\\]|.')
OVERRIDES = _ptp_config.value('overrides_7442a70175')
SEGMENTS = {('STORY_01/SCRIPT/504.DAT', 57, 0): [(1, '（？）'), (1, '「我来也大哥？要说伤的话我也有」')], ('STORY_01/SCRIPT/701.DAT', 257, 0): [(3, '「啧，没办法啊……。喂，你，别从这儿出去啊！？先说好，我可不是担心你」'), (1, '「嗯」')]}
TERMS = list(L.CHARACTER_NAMES.values()) + list(L.SHORT_NAMES.values()) + list(L.GLOSSARY_TERMS.values()) + ['片桐', '小枫', '枫小姐', '片桐同学', '学姐', '学长', '前辈', '老师', '真田高等修炼院', '心动之术', '毕业课题', '旋风之术', '辰雷针之术', '真田十勇士', '真田勇士队', '忍术', '不知不觉', '没想到', '对不起', '不好意思', '没什么', '没关系', '无论如何', '好不容易', '与此同时', '也就是说', '说起来', '一个人', '两个人', '不管怎样', '总而言之', '花吹雪恋绘卷', '雪月花恋绘卷', '甘蜜花绘卷', '万花彩绘卷', '咒术忍术', '学业优秀', '安分了些', '入队资格', '幻术使用者', '所爱之人', '真田幸村公', '心跳加速', '体贴之心', '德川余党事件', '德川残党事件', '非常抱歉', '的样子', '的关系', '的地方']
TERMS += [name + suffix for name in ('猿飞', '雾隐', '由利', '服部', '宇喜多', '穴山', '真田', '丰臣', '藤原') for suffix in ('同学', '君', '老师', '前辈', '先生', '大人')]
for word in TERMS:
    if word:
        jieba.add_word(word, 10000000)

def expanded(token, stress=False):
    m = re.fullmatch('#Name\\[(\\d+)\\]', token)
    if m:
        return '某' * 5 if stress else {1: '片桐', 2: '枫'}[int(m[1])]
    if token.startswith('#'):
        return ''
    return '' if token == '\t' else token

@lru_cache(maxsize=1024)
def char_size(char):
    g = FONT['glyphs'][FONT['mapping'][utf8key(char)]]
    return (g['width'] * SIZE / g['height'], (g['width'] + SPACING) * SIZE / g['height'])

def extent(tokens, stress=False):
    pen = right = 0.0
    for token in tokens:
        for char in expanded(token, stress):
            width, step = char_size(char)
            right = max(right, pen + width)
            pen += step
    return right

def word_boundaries(tokens):
    text = ''.join((expanded(t) for t in tokens))
    ends = set()
    pos = 0
    for word in jieba.cut(text, HMM=False):
        pos += len(word)
        ends.add(pos)
    positions = []
    pos = 0
    for t in tokens:
        pos += len(expanded(t))
        positions.append(pos)
    return {i + 1 for i, pos in enumerate(positions) if pos in ends}

@lru_cache(maxsize=100000)
def plan(text, width=WIDTH, max_rows=MAX_ROWS, optional=True):
    assert '#n' not in text and '\n' not in text and ('\r' not in text)
    tokens = ATOMS.findall(text)
    n = len(tokens)
    if not n:
        return (('',), (), 0.0)
    if text in OVERRIDES:
        lines = OVERRIDES[text]
        assert ''.join(lines) == text
        assert all((max(extent(ATOMS.findall(s)), extent(ATOMS.findall(s), True)) <= width for s in lines))
        points = []
        position = 0
        for s in lines[:-1]:
            position += len(ATOMS.findall(s))
            points.append((position, 'reviewed-semantic'))
        return (tuple(lines), tuple(points), max(extent(tokens), extent(tokens, True)))
    vis = [expanded(t) for t in tokens]
    advances = [0.0]
    stress_advances = [0.0]
    lengths = [0]
    for token, v in zip(tokens, vis):
        advances.append(advances[-1] + sum((char_size(c)[1] for c in v)))
        stress_advances.append(stress_advances[-1] + sum((char_size(c)[1] for c in expanded(token, True))))
        lengths.append(lengths[-1] + len(v))

    def measured(a, b):
        if lengths[b] == lengths[a]:
            return 0.0
        return max(advances[b] - advances[a], stress_advances[b] - stress_advances[a]) + 4.375
    words = word_boundaries(tokens)
    boundaries = {0: ('start', 0), n: ('end', 0)}
    for i in range(1, n):
        if not vis[i - 1] or not vis[i]:
            continue
        a = vis[i - 1][-1]
        b = vis[i][0]
        if b in FORBID_START or a in FORBID_END:
            continue
        if a == b and a in '…‥—―ー～〜':
            continue
        if a.isascii() and a.isalnum() and b.isascii() and b.isalnum():
            continue
        if a in PRIMARY:
            boundaries[i] = ('sentence/comma', 0)
        elif a in SECONDARY:
            boundaries[i] = ('other-punctuation', 24)
        elif a in '」』）”’》】' and i >= 2 and vis[i - 2] and (vis[i - 2][-1] in PRIMARY):
            boundaries[i] = ('sentence/comma', 0)
        elif i in words:
            if b in '的地得了着过们性化者些' or a in '把被和与及将其第的地得在为而':
                continue
            boundaries[i] = ('phrase', 120)
    whole = measured(0, n)
    total_visible = sum((len(v) for v in vis))
    if whole <= width:
        if optional and total_visible > 15:
            options = []
            for i, (kind, cost) in boundaries.items():
                if i in (0, n) or kind != 'sentence/comma':
                    continue
                left = len(''.join(vis[:i]).strip('「」『』（）“”‘’ \t\u3000'))
                right = len(''.join(vis[i:]).strip('「」『』（）“”‘’ \t\u3000'))
                if min(left, right) < 7 or max(left, right) > min(left, right) * 2.1:
                    continue
                options.append((abs(left - right), i))
            if options:
                _, i = min(options)
                return ((''.join(tokens[:i]), ''.join(tokens[i:])), ((i, boundaries[i][0]),), whole)
        return ((text,), (), whole)
    points = sorted(boundaries)

    @lru_cache(None)
    def solve(at, remaining):
        if at == n:
            return (0.0, ())
        if remaining == 0:
            return None
        candidates = []
        for stop in points:
            if stop <= at:
                continue
            w = measured(at, stop)
            if w > width + 0.001:
                break
            length = lengths[stop] - lengths[at]
            if length == 0:
                continue
            tail = solve(stop, remaining - 1)
            if tail is None:
                continue
            lexical = ''.join(vis[at:stop]).strip('「」『』（） \u3000\t')
            useful = len(lexical)
            penalty = 300 + boundaries[stop][1] + max(0, 7 - useful) ** 2 * 40
            penalty += max(0, 0.33 - w / width) * 3000
            candidates.append((penalty + tail[0], (stop,) + tail[1]))
        return min(candidates, key=lambda r: (r[0], -r[1][0])) if candidates else None
    result = solve(0, max_rows)
    if result is None:
        return ((), (), whole)
    cuts = result[1]
    start = 0
    lines = []
    kinds = []
    for stop in cuts:
        lines.append(''.join(tokens[start:stop]))
        start = stop
        if stop != n:
            kinds.append((stop, boundaries[stop][0]))
    assert ''.join(lines) == text
    return (tuple(lines), tuple(kinds), whole)

def main():
    state = json.loads((WORK / 'wording_review/state.json').read_text('utf-8'))
    assert state['wording_frozen']
    output = []
    issues = []
    stats = Counter()
    max_width = max_rows = 0
    fieldmap = defaultdict(dict)
    with (WORK / 'wording_review/frozen_pages.jsonl').open(encoding='utf-8') as handle:
        for index, line in enumerate(handle):
            page = json.loads(line)
            variants = []
            for vi, v in enumerate(page['variants']):
                selector = f"{page['file']}:{page['group_index']}:{vi}"
                fields = v['source_fields']
                n = len(fields)
                segments = SEGMENTS.get((page['file'], page['group_index'], vi), [(n, v['text'])])
                assert ''.join((text for count, text in segments)) == v['text']
                assert sum((count for count, text in segments)) == n
                lines = []
                cuts = []
                values = []
                segment_proof = []
                original_width = 0.0
                for count, text in segments:
                    sublines, subcuts, whole = plan(text, optional=page['kind'] == 'scenario')
                    if not sublines:
                        break
                    if len(sublines) <= count:
                        subvalues = [''] * (count - len(sublines)) + list(sublines)
                    else:
                        subvalues = list(sublines[:count - 1]) + ['#n'.join(sublines[count - 1:])]
                    segment_proof.append({'text': text, 'lines': list(sublines), 'field_values': subvalues, 'source_field_count': count})
                    lines.extend(sublines)
                    cuts.extend(subcuts)
                    values.extend(subvalues)
                    original_width = max(original_width, whole)
                if len(segment_proof) != len(segments):
                    lines = []
                if not lines:
                    issues.append({'selector': selector, 'text': v['text'], 'source': v['source'], 'whole_width': original_width, 'reason': 'no word-safe plan within reference geometry'})
                    continue
                assert ''.join(lines) == v['text']
                assert all((not ''.join((expanded(t) for t in ATOMS.findall(ln))).startswith(tuple(FORBID_START)) for ln in lines[1:])), (selector, v['text'], lines, cuts)
                widths = [max(extent(ATOMS.findall(ln)), extent(ATOMS.findall(ln), True)) for ln in lines]
                assert max(widths) <= WIDTH + 0.001
                stats['variants'] += 1
                stats['review_trigger_over15'] += len(legacy.MACRO_RE.sub('', v['text'])) > 15
                stats['multiline'] += len(lines) > 1
                stats.update((k for _, k in cuts))
                max_width = max(max_width, *widths)
                max_rows = max(max_rows, len(lines))
                assert len(values) == n and ''.join((s.replace('#n', '') for s in values)) == v['text']
                for source, target in zip(fields, values):
                    assert source['field'] not in fieldmap[page['file']] or fieldmap[page['file']][source['field']] == target
                    fieldmap[page['file']][source['field']] = target
                variants.append({'text': v['text'], 'lines': list(lines), 'widths': widths, 'cuts': list(cuts), 'field_values': values, 'display_segments': segment_proof, 'intervening_switch_boundary_preserved': len(segments) > 1})
            output.append({'file': page['file'], 'group_index': page['group_index'], 'kind': page['kind'], 'variants': variants})
            if index and index % 15000 == 0:
                progress(f'语义软换行已检查{index}组；按原生字形advance测宽，正文和控制码保持冻结，待核异常{len(issues)}。')
    dump('layout/field_targets.json', {f: {str(k): v for k, v in t.items()} for f, t in fieldmap.items()})
    dump('layout/issues.json', issues)
    dest = WORK / 'layout/pages.jsonl'
    with dest.open('w', encoding='utf-8') as handle:
        for p in output:
            handle.write(json.dumps(p, ensure_ascii=False) + '\n')
    report = {'counts': dict(stats), 'maximum_planned_width': max_width, 'maximum_rows': max_rows, 'issues': len(issues), 'source_flat_sha256': sha((WORK / 'main.flat').read_bytes()), 'font_sha256': sha((WORK / 'fonts_final/advfont.ffu').read_bytes()), 'wording_sha256': state['frozen_pages_sha256'], 'layout_sha256': sha(dest.read_bytes()), 'font_index': 1, 'font_size': SIZE, 'native_spacing': SPACING, 'native_row_pitch': 35, 'reference_canvas': [960, 544], 'ordinary_frame_height': 176, 'text_origin': [44, 394], 'candidate_content_rect': [44, 394, 872, 144], 'reference_max_rows': MAX_ROWS, 'retail_hard_clip_width_proven': False, 'custom_name_stress_characters_per_part': 5, 'native_glyph_origin_step': 30.625, 'reference_fullwidth_per_line': 28, 'reviewed_intervening_switch_groups': len(SEGMENTS), 'reviewed_exact_text_overrides': len(OVERRIDES), 'policy': 'Punctuation-first semantic soft wraps, original 35-size/-10 tracking; 872-unit symmetric-inset candidate reference. No fixed15-character cap; no changed page/branch commands.', 'runtime_tested': False}
    dump('layout/report.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
