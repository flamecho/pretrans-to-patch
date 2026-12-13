"""Punctuation-first soft wrapping with frozen wording and immutable controls."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
import functools
import logging
import math
import re
import jieba
import jieba.posseg
from project import *
read_font = font_helper('uf_font').read_font
utf8key = font_helper('uf_font').utf8key
PRIMARY = '。，'
SECONDARY = '！？；：、!?;:,'
CLOSE = '，。！？；：、」』）》】）…,.!?;:)]}”’'
OPEN = '「『（《【({[“‘'
NAMES = {1: '自定义五字名', 2: '自定昵称'}
TOKEN = re.compile('#[A-Za-z]+\\[[^\\]]*\\]|#n|.', re.S)

def display_text(text):
    return CONTROL.sub(lambda m: NAMES[int(m[0][6:-1])] if m[0].startswith('#Name[') else '', text)

class Planner:

    def __init__(self):
        self.fonts = {n: read_font((WORK / 'fonts_full' / n).read_bytes()) for n in ('advfont.ffu', 'advfont2.ffu', 'sysfont.ffu')}
        jieba.setLogLevel(logging.ERROR)
        jieba.initialize()
        for word in ('理夏德', '卢德维克', '米亚修', '尤泽夫', '亨里克', '阿尔乌斯', '皮斯基斯', '塔尔梅', '白车轴草', '虹色粉末', '巴尔特洛特'):
            jieba.add_word(word, freq=100000)
        from audit_beasts import PROFILE
        labels = {unmark(r['target']) for r in load(WORK / 'baseline_audit/all_strings.json') if r['opcode'] in {p['name'] for p in PROFILE.values()} and r['parameter'] == 0}
        self.protected = {re.sub('[0-9]+$', '', label) for label in labels if '#' not in label}
        self.protected.update(('雅德维加', '米滕斯', '佩尔瓦', '罗兹姆', '白车轴草', '虹色粉末', '阿尔乌斯', '皮斯基斯', '巴尔特洛特', '自由毛茸茸系统', '金丝雀', '怎么回事', '下去', '起来', '出来', '进去', '过来', '过去', '下来', '上去', '回去', '回来', '低鸣', '鸣啭', '消沉下去', '慌慌张张', 'FMMS（自由毛茸茸系统）'))
        self.protected.update(('没能', '不能', '不会', '没法', '无法', '不要', '不想', '不用', '并不', '并非', '我父亲', '我母亲', '叔父大人', '父亲大人', '母亲大人', '哥哥大人', '轻轻拍', '鲁德', '尤莉', '尤丽', '尤利', '雅德维加大人'))
        self.protected.update(('彻底消沉下去', '彻底消沉', '一直以来', '毫不犹豫', '不知不觉', '情不自禁', '忍不住', '来不及', '不得不', '是不是', '为什么', '不管怎样'))
        self.protected.update(('感觉到', '感觉得到', '意识到', '意识不到', '听得到', '听不到', '看得到', '看不到', '看得见', '看不见', '劈下', '弹开', '接住', '并肩走下去', '夺眶而出', '连滚带爬', '全盘相信'))
        self.protected.update(('好好说出来才行', '像没事人一样', '我呼唤', '我脑海', '自己身体', '」似的', '』似的', '魔女之血'))
        names = {re.sub('[0-9]+$', '', label) for label in labels if '#' not in label and label}
        names.update(('巴尔特洛特', '伊格纳齐', '莱玛', '米亚修', '亨里克', '尤泽夫', '雅德维加'))
        self.protected.update((name + suffix for name in names for suffix in ('先生', '大人', '殿下', '陛下')))
        for word in self.protected:
            jieba.add_word(word, freq=100000)
        self.protected_pattern = re.compile('|'.join((re.escape(w) for w in sorted(self.protected, key=lambda w: (-len(w), w)) if w)))

    def width(self, text, font_name='advfont.ffu', size=32, tracking=2, scale_start=1):
        font = self.fonts[font_name]
        scale = scale_start
        advance = 0
        right = 0
        for token in TOKEN.findall(text):
            if token.startswith('#Scale['):
                scale = float(token[7:-1])
                continue
            if token.startswith('#Name['):
                chars = NAMES[int(token[6:-1])]
            elif token.startswith('#'):
                continue
            else:
                chars = token
            for char in chars:
                width = font.glyphs[font.mapping[utf8key(char)]][0]
                factor = size / 48 * scale if font_name != 'sysfont.ffu' else size / 33 * scale
                right = advance + width * factor
                advance += (width + tracking) * factor
        return right

    def plan(self, text, font_name='advfont.ffu', size=32, limit=616, max_rows=4, optional=True, tracking=2):
        assert '#n' not in text
        from reviewed_cases import reviewed_plan
        reviewed = reviewed_plan(text)
        if reviewed is not None:
            wrapped, reasons = reviewed
            assert flat(wrapped) == text and wrapped.count('#n') + 1 <= max_rows
            assert all((self.width(part, font_name, size, tracking) <= limit for part in wrapped.split('#n')))
            return (wrapped, reasons)
        tokens = TOKEN.findall(text)
        offsets = [0]
        for token in tokens:
            offsets.append(offsets[-1] + len(token))
        plain = ''.join(('¤' if token.startswith('#Name[') else token for token in tokens if not token.startswith('#') or token.startswith('#Name[')))
        if not plain:
            return (text, [])
        phrase_positions = set()
        plain_pos = 0
        for token in jieba.cut(plain, HMM=False):
            plain_pos += len(token)
            phrase_positions.add(plain_pos)
        word_ends = {}
        word_starts = {}
        plain_pos = 0
        for word in jieba.posseg.cut(plain, HMM=False):
            word_starts[plain_pos] = (word.word, word.flag)
            plain_pos += len(word.word)
            word_ends[plain_pos] = (word.word, word.flag)
        protected_positions = set()
        for match in self.protected_pattern.finditer(text):
            protected_positions.update(range(match.start() + 1, match.end()))
        for match in re.finditer('[A-Za-z0-9]+', text):
            protected_positions.update(range(match.start() + 1, match.end()))
        for match in re.finditer('[0-9０-９一二三四五六七八九十百千]+(?:年间|年|个月|月|天|日|岁|次|个|人|名|只|本|位|件|种|条|张|份|点|分钟|小时)', text):
            protected_positions.update(range(match.start() + 1, match.end()))
        for match in re.finditer('帮得上[^，。！？；：]{1,15}忙', text):
            protected_positions.update(range(match.start() + 1, match.end()))
        for match in re.finditer('([\\u3400-\\u9fff])([—―]+)([\\u3400-\\u9fff])', text):
            if ''.join((match[1], match[3])) in ('更加', '一样', '真的', '不是', '可以', '非常', '所以', '因为', '什么', '怎么'):
                protected_positions.update(range(match.start() + 1, match.end()))
        visible = 0
        boundaries = []
        scale = 1
        risks = {}
        for i, token in enumerate(tokens):
            if token.startswith('#Scale['):
                scale = float(token[7:-1])
            if token.startswith('#') and (not token.startswith('#Name[')):
                continue
            visible += 1
            j = i + 1
            while j < len(tokens) and tokens[j].startswith('#') and (not tokens[j].startswith('#Name[')):
                j += 1
            following = tokens[j] if j < len(tokens) else ''
            if following and (following in CLOSE or token in OPEN):
                continue
            at = offsets[i + 1]
            if token in PRIMARY:
                rank = 0
            elif token in SECONDARY:
                rank = 1
            elif token in '…—―':
                if following in '…—―':
                    continue
                rank = 1 if following in '「『（' else 3
            elif visible in phrase_positions:
                rank = 2
            else:
                rank = 4
            if rank >= 2:
                if at in protected_positions:
                    continue
                if token in '的地得在把被给和与及向从为将很更最也都并又就才所而其这那没不便正仍还曾再':
                    continue
                if following in '的地得了着过们':
                    continue
                if following in '呢吧啊呀哦吗嘛啦':
                    continue
                tail = text[at:]
                if tail.startswith(('起来', '出来', '进去', '下去', '下来', '上去', '过来', '过去', '回去', '回来')):
                    continue
                left_word, left_pos = word_ends.get(visible, ('', ''))
                right_word, right_pos = word_starts.get(visible, ('', ''))
                if left_pos.startswith('d') and right_pos.startswith(('v', 'a')):
                    continue
                if left_pos.startswith('r') and right_pos.startswith('n'):
                    continue
                if left_word in ('只', '才', '竟', '竟然', '究竟', '明明', '一直', '早就', '仍然', '依然', '会', '能', '想', '要', '可以', '必须', '应该', '愿意', '打算', '决定', '这些', '那些', '某些', '每个', '整个', '所有'):
                    continue
                if left_pos.startswith('v') and following in '上下出入起进回开到':
                    continue
                if left_pos.startswith('v') and right_word in ('在', '给', '着', '了', '过'):
                    continue
                if token in '着了过' and right_pos.startswith(('n', 'r', 'm', 'v')):
                    continue
                if following in '前后中内外' and left_pos.startswith('n'):
                    continue
                risk = 3
                if right_pos.startswith('n') and left_pos.startswith(('a', 'n', 'm', 'q')):
                    risk = 7
                elif left_pos.startswith('v') and right_pos.startswith(('n', 'r')):
                    risk = 6
                elif left_pos.startswith(('d', 'a')) and right_pos.startswith(('v', 'a')):
                    risk = 8
                elif left_pos.startswith(('n', 'r')) and right_pos.startswith(('v', 'd')):
                    risk = 2
                if tail.startswith(('但', '却', '不过', '因为', '所以', '而且', '并且', '然后', '接着', '于是', '为了', '只要', '如果', '虽然', '就算', '即使', '仿佛', '似乎')):
                    risk = 0
                elif tail.startswith(('可以', '能够', '必须', '应该', '不得不', '想要', '决定', '觉得', '感到', '看到', '听到', '能', '会')):
                    risk = 1
                if left_word in ('时', '后', '前', '之后', '以前', '时候', '期间'):
                    risk = min(risk, 1)
                risks[at] = risk
            boundaries.append((at, rank, scale))
        boundaries.append((len(text), -1, scale))
        scales = {0: 1, **{at: sc for at, _, sc in boundaries}}

        @functools.lru_cache(None)
        def measured(a, b):
            return self.width(text[a:b], font_name, size, tracking=tracking, scale_start=scales[a])

        @functools.lru_cache(None)
        def solve(start, rows):
            if measured(start, len(text)) <= limit:
                tail_visible = display_text(text[start:]).strip('「」『』（）…—―。！？，、 ')
                short = int(start > 0 and len(tail_visible) < 3 and (text[start - 1] not in '。！？!?'))
                return ((0, short, 0, 0, 0, 0, 0), ())
            if rows <= 1:
                return None
            choices = []
            for at, rank, _ in boundaries:
                if not start < at < len(text):
                    continue
                if len(display_text(text[start:at])) < 3:
                    continue
                if measured(start, at) > limit:
                    continue
                tail = solve(at, rows - 1)
                if tail is None:
                    continue
                cost, rest = tail
                visible_part = display_text(text[start:at]).strip('「」『』（）…—―。！？，、 ')
                short = int(len(visible_part) < 3 and text[at - 1] not in '。！？!?')
                addition = (int(rank == 4), short, int(rank == 2), int(rank == 3), int(rank == 1), risks.get(at, 0), 1)
                total = tuple((a + b for a, b in zip(cost, addition)))
                cuts = ((at, rank),) + rest
                choices.append((total, tuple((-p for p, _ in cuts)), cuts))
            if not choices:
                return None
            best = min(choices)
            return (best[0], best[2])
        answer = solve(0, max_rows)
        if answer is None:
            raise ValueError(('Page exceeds proven row budget', max_rows, text))
        cuts = list(answer[1])
        reason = []
        if not cuts and optional and (len(plain) > 15):
            candidates = [b for b in boundaries if 0 < b[0] < len(text) and b[1] <= 1 and (len(display_text(text[:b[0]])) >= 5) and (len(display_text(text[b[0]:]).strip('「」『』（）…—―。！？，、 ')) >= 3)]
            if candidates:
                at, rank, _ = min(candidates, key=lambda b: (b[1], b[0]))
                cuts = [(at, rank)]
                reason = [{'offset': at, 'kind': 'optional punctuation', 'rank': rank}]
        if not reason:
            reason = [{'offset': at, 'kind': 'width punctuation' if rank < 2 else 'width phrase', 'rank': rank} for at, rank in cuts]
        points = [at for at, _ in cuts]
        points = sorted(set(points))
        parts = []
        previous = 0
        for at in points + [len(text)]:
            parts.append(text[previous:at])
            previous = at
        output = '#n'.join(parts)
        assert flat(output) == text
        assert CONTROL.findall(output.replace('#n', '')) == CONTROL.findall(text)
        for part in parts[1:]:
            visible_text = display_text(part)
            assert not visible_text or visible_text[0] not in CLOSE, (text, parts)
        return (output, [r for r in reason if r['offset'] in points])

def main():
    planner = Planner()
    frozen = load(WORK / 'text/frozen_pages.json')
    plans = []
    stats = Counter()
    review = []
    for index, row in enumerate(frozen):
        if row['kind'] != 'B':
            plans.append(dict(row, wrapped=row['text'], breaks=[]))
            continue
        font = 'advfont.ffu' if row['archive'] == 'STORY_01' else 'advfont2.ffu'
        wrapped, breaks = planner.plan(row['text'], font_name=font)
        plan = dict(row, wrapped=wrapped, breaks=breaks, font=font, logical_size=32, logical_width=616, max_rows=4)
        plans.append(plan)
        stats['pages'] += 1
        stats['soft_breaks'] += wrapped.count('#n')
        stats['rows_' + str(wrapped.count('#n') + 1)] += 1
        stats['phrase_breaks'] += sum((b['rank'] >= 2 for b in breaks))
        if any((b['rank'] >= 2 for b in breaks)):
            review.append(plan)
        if index % 5000 == 0:
            print('layout', index, '/', len(frozen), flush=True)
    save(WORK / 'layout/page_plans.json', plans)
    save(WORK / 'layout/phrase_review.json', review)
    save(WORK / 'layout/proof.json', {'counts': dict(stats), 'frozen_sha256': sha((WORK / 'text/frozen_pages.json').read_bytes()), 'plans_sha256': sha((WORK / 'layout/page_plans.json').read_bytes()), 'runtime_tested': False})
    progress(f"全文标点优先软换行已安排：{stats['pages']}组正文、{stats['soft_breaks']}个软换行；需逐项复核的宽度强制短语断点{len(review)}组。去软换行后译文和控制码保持冻结基线。")
if __name__ == '__main__':
    main()
