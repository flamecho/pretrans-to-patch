"""Chinese phrase/punctuation soft wrapping using measured native advances."""
import _ptp_source_config_4926b2fba5 as _ptp_config
from pathlib import Path
from collections import Counter
import json, sys, re, math, functools
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK), _ptp_config.value('input_1f1edbc4fd')]
import jieba
from bws_ffu_font import read_uf, utf8key
from prepare_revision import plain, dump
TOKEN = re.compile('#[A-Za-z_0-9]+\\[[^\\]]*\\]|~G[HF]~|.', re.S)
SOFT = re.compile('#n|\\\\n|\\r\\n|\\r|\\n')
NAME = re.compile('#Name\\[(\\d+)\\]')
CLOSE = '，。！？；：、」』）》】）…,.!?;:)]}”’'
OPEN = '「『（《【({[“‘'
font = None

def strip_soft(t):
    return SOFT.sub('', t)

def expand(t, custom=False):
    return NAME.sub(lambda m: '自定义姓名' if custom else {1: '姬乃', 2: '京子', 3: '京子'}[int(m[1])], t)

@functools.lru_cache(maxsize=20000)
def widths(char):
    return font.glyphs[font.mapping[utf8key(char)]][0]

def line_width(tokens, custom=False):
    chars = ''.join((expand(t, custom) if t.startswith('#Name[') else '' if t.startswith('#') or t.startswith('~G') else t for t in tokens))
    x = 0
    right = 0
    for c in chars:
        w = widths(c)
        right = x + w * 48 / 99
        x += (w + (0 if c in CLOSE else 6)) * 48 / 99
    return right

def wrap(text, limit):
    flat = strip_soft(text)
    tokens = TOKEN.findall(flat)
    assert ''.join(tokens) == flat
    visible = [i for i, t in enumerate(tokens) if not (t.startswith('#') and (not t.startswith('#Name['))) and (not t.startswith('~G'))]
    custom = '#Name[' in text
    if line_width(tokens, custom) <= limit - 3:
        return (flat, [], [])
    simple = ''.join((tokens[i] if len(tokens[i]) == 1 else '名' for i in visible))
    wordpoints = set()
    at = 0
    for word in jieba.cut(simple, HMM=False):
        at += len(word)
        wordpoints.add(at)
    for m in re.finditer('([啊呀哇呜哦嘶])\\1{3,}', simple):
        wordpoints.update(range(m.start() + 2, m.end() - 1))
    forbidden = set()
    for word in ('大小姐', '真之介先生', '皋月小姐', '朝比奈老师', '乌丸先生', '乌丸同学', '星野先生', '星野同学', '道明寺少爷', '真之介', '姬乃', '京子', '皋月', '天马', '幸斗', '彼方', '朝比奈', '乌丸', '道明寺', '星野', '没想到', '不可能', '为什么', '怎么会', '不知道', '也许', '因为', '所以', '但是', '可是', '如果', '虽然', '已经', '应该', '似乎', '难道', '原来', '的话', '的时候', '一样', '这么', '那么', '什么', '自己', '我们', '你们', '他们', '她们', '一个', '不会', '不能', '不要', '没有', '可以', '一定', '觉得', '喜欢', '现在'):
        for m in re.finditer(re.escape(word), simple):
            forbidden.update(range(m.start() + 1, m.end()))
    for name in ('真之介', '皋月', '天马', '幸斗', '彼方', '星野', '乌丸', '朝比奈', '道明寺', '小京'):
        for title in ('先生', '同学', '老师', '大人', '小姐', '少爷', '姐姐', '哥哥', '姐', '哥'):
            word = name + title
            for m in re.finditer(re.escape(word), simple):
                forbidden.update(range(m.start() + 1, m.end()))
    cuts = [0] + [visible[j] for j in range(1, len(visible))] + [len(tokens)]
    n = len(visible)
    memo = {n: (0, [])}
    fallback = []

    def solve(a):
        if a in memo:
            return memo[a]
        best = (float('inf'), [])
        for b in range(a + 1, n + 1):
            segment = tokens[cuts[a]:cuts[b]]
            w = line_width(segment, custom)
            if w > limit - 3:
                break
            if b < n:
                left = simple[b - 1]
                right = simple[b]
                if right in CLOSE or left in OPEN or (left == right and left in '…—―－'):
                    continue
                if b in forbidden:
                    continue
                sustained = left == right and left in '啊呀哇呜哦嘶' and (b in wordpoints)
                if right in '的地得了着过吗呢吧呀啊啦么们' and left not in '。，！？；：、…—―' and (not sustained):
                    continue
                if left in '的地得在把被让从向和与及而对给跟将到于以因用都也又还才再正更很最就只便却仍已未曾个条枚位名张封本段间块双件所座杯瓶束台':
                    continue
                if simple[:b].endswith(('告诉', '准备', '拿给', '喜欢', '变成', '看着', '跟随', '叫做', '称为', '所谓', '看到', '找到', '拥有', '发现', '相信')):
                    continue
                kind = 0 if left in '。，' else 1 if left in '！？；：、!?;,' else 2 if left in '…—―' else 3 if b in wordpoints else 6
                if kind == 6:
                    continue
            else:
                kind = 0
            rest, points = solve(b)
            count = b - a
            cost = 1000 + kind * 35 + max(0, 0.65 - w / limit) ** 2 * 400 + max(0, 5 - count) ** 2 * 55
            if b == n and a > 0:
                cost += max(0, 0.3 - w / limit) * 300
            candidate = (cost + rest, [b] + points)
            if candidate[0] < best[0]:
                best = candidate
        memo[a] = best
        return best
    score, points = solve(0)
    if not points:
        return (flat, [], ['unresolved_semantic_plan'])
    actual = [cuts[b] for b in points[:-1]]
    out = []
    last = 0
    for p in actual:
        out.extend(tokens[last:p])
        out.append('#n')
        last = p
    out.extend(tokens[last:])
    result = ''.join(out)
    assert strip_soft(result) == flat
    assert re.findall('#[A-Za-z_0-9]+\\[[^\\]]*\\]', result) == re.findall('#[A-Za-z_0-9]+\\[[^\\]]*\\]', text)
    for b in points[:-1]:
        if simple[b - 1] not in '。，！？；：、!?;,':
            fallback.append({'left': simple[max(0, b - 8):b], 'right': simple[b:b + 8], 'boundary': 'phrase' if b in wordpoints else 'contextual_ellipsis_dash_or_fallback'})
    return (result, points, fallback)

def main():
    global font
    font = read_uf((WORK / 'fonts/advfont.ffu').read_bytes())
    for word in ('真之介', '大小姐', '姬乃', '京子', '皋月', '朝比奈', '道明寺', '乌丸幸斗', '星野彼方', '玻璃心脏', '游戏厅'):
        jieba.add_word(word, freq=100000)
    from ghp_native_renderer import Renderer
    renderer = Renderer((WORK / 'main.revision.flat').read_bytes(), {k: (WORK / 'fonts' / (k + '.ffu')).read_bytes() for k in ('advfont', 'sysfont')})
    counts = Counter()
    review = []
    rows = []
    changes = []
    calibrations = []
    for line in (WORK / 'reviewed_fields.jsonl').open(encoding='utf-8'):
        r = json.loads(line)
        text = r['reviewed']
        r['layout'] = text
        if '~GH~' in text or '~GF~' in text:
            counts['evaluated_pages'] += 1
            limit = 775 if '~GH~' in text else 856
            if '#Scale[' in text or '#Pos[' in text:
                q = renderer.render(expand(strip_soft(text), True))
                scales = [(p['right'] - p['left']) / widths(p['char']) / (48 / 99) for p in q['placements']]
                if scales:
                    ratio = max(scales)
                    x = max(0, q['placements'][0]['left'])
                    limit = (limit - x) / ratio
                    calibrations.append({'id': r['id'], 'native_ratio': ratio, 'native_left': x, 'normalized_limit': limit})
            target, points, falls = wrap(text, limit)
            r['layout'] = target
            assert strip_soft(target) == strip_soft(text)
            counts['reflowed_pages'] += target != text
            counts['inserted_soft_breaks'] += target.count('#n')
            if target != text:
                changes.append({'id': r['id'], 'file': r['file'], 'source_field': r['source_field'], 'baseline_field': r['baseline_field'], 'before': text, 'after': target, 'points': points})
            if falls:
                review.append({'id': r['id'], 'text': target, 'boundaries': falls})
        rows.append(r)
    with (WORK / 'layout_fields.jsonl').open('w', encoding='utf-8') as out:
        for r in rows:
            out.write(json.dumps(r, ensure_ascii=False) + '\n')
    dump('soft_wrap_changes.json', changes)
    dump('phrase_boundary_review.json', review)
    dump('styled_wrap_calibration.json', calibrations)
    dump('layout_plan.json', {'counts': dict(counts), 'phrase_review_pages': len(review), 'policy': '15 characters triggers review; measured native widths; sentence/comma, other punctuation, phrase; controls immutable', 'runtime_tested': False})
    print('LAYOUT PLAN', dict(counts), 'phrase boundaries', len(review), flush=True)
if __name__ == '__main__':
    main()
