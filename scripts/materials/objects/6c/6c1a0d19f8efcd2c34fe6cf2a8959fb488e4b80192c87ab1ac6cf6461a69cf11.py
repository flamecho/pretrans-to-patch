"""Native-width, punctuation-first soft wrapping; wording is immutable."""
from collections import Counter, defaultdict
from functools import lru_cache
import re
import sys
from project import *
sys.path.insert(0, str(PATCH_SKILL / 'dependencies/python/py3-none-any'))
import jieba
from extract_visible_records import TAG, ATTR, trim_comment
CLOSING = '，。！？；：、,.!?;:）】》」』〕〉”’％%'
OPENING = '（【《「『〔〈“‘'
STRONG = '，。！？,.!?'
OTHER = '；：;:、'
TOKEN = re.compile('%name%|[A-Za-z0-9Ａ-Ｚａ-ｚ０-９]+(?:[\\-_.][A-Za-z0-9Ａ-Ｚａ-ｚ０-９]+)*|…+|[—―─]+|.', re.S)

class Wrapper:

    def __init__(self):
        self.adv = {int(k): v for k, v in json.loads((WORK / 'font_advance_map.json').read_text('utf8')).items()}
        self.fallbacks = []
        jieba.setLogLevel(40)
        self.protected = set()
        for r in json.loads((WORK / 'primary_field_supplements.json').read_text('utf8')):
            if r['role'] == 'speaker':
                for t in re.split('[・＆&？]', r['target']):
                    if len(t) >= 2:
                        self.protected.add(t)
                        jieba.add_word(t, 10000000)
        for r in json.loads((WORK / 'managedui_glossary_words.json').read_text('utf8')):
            if len(r['target']) >= 2:
                self.protected.add(r['target'])
                jieba.add_word(r['target'], 1000000)
        self.protected_patterns = [re.compile(re.escape(t)) for t in self.protected]
        for word in ('本大爷', '两个人', '一个人', '这句话', '那句话', '每一天', '每天每天', '越来越', '最上级', '不会', '不能', '不要', '不想', '真想', '好像', '这件事', '那件事', '怎么会', '说不定', '不知不觉', '神魂颠倒', '哈马汁', '巴比快乐阿滨时光', '误会型人类', '牵在一起', '今井同学'):
            self.protected.add(word)
            jieba.add_word(word, 10000000)
        self.protected_patterns = [re.compile(re.escape(t)) for t in self.protected]

    def width(self, text, size=14, name_length=5):
        text = text.replace('%name%', '千' * name_length)
        return sum((self.adv.get(ord(c), 24) for c in text if c not in '\r\n')) * size * 16 / 220

    @lru_cache(maxsize=100000)
    def wrap(self, text, width, maxrows, size=14, optional=True, compact=False):
        if not text:
            return ([], [])
        atoms = list(TOKEN.finditer(text))
        legal = {m.end() for m in atoms}
        legal.add(0)
        boundaries = {0: 0, len(text): 0}
        segcuts = set()
        cursor = 0
        for word in jieba.cut(text, HMM=False):
            cursor += len(word)
            segcuts.add(cursor)
        forbidden = set()
        for pattern in self.protected_patterns:
            for m in pattern.finditer(text):
                forbidden.update(range(m.start() + 1, m.end()))
        for i in sorted(legal):
            if not 0 < i < len(text):
                continue
            if i in forbidden or text[i] in CLOSING or text[i - 1] in OPENING:
                continue
            previous = text[i - 1]
            probe = i - 1
            while probe > 0 and text[probe] in '」』）】》”’':
                probe -= 1
            tail = text[probe]
            if tail in STRONG:
                boundaries[i] = 0
            elif tail in OTHER:
                boundaries[i] = 1
            elif previous in '…—―─':
                if i >= 3 and len(text) - i >= 3 and (text[i] not in '了的着呢吧吗么啊呀哦、，。！？'):
                    boundaries[i] = 1
            elif i in segcuts:
                repeated_cry = text[i] == previous and i >= 3 and (text[i - 3:i] == previous * 3)
                if previous not in '不没未很太更最第老小把被给从向对在与及和而或但这那每所为的地得之' and (text[i] not in '的地得着过了们啊呢吧嘛哟哦啦呀呦哇诶唉嗯型般' or repeated_cry):
                    boundaries[i] = 2
        cuts = sorted(boundaries)
        targetrows = 1
        if optional and len(text.replace('%name%', '千寻')) > 15 and (self.width(text, size) <= width):
            meaningful = [i for i in cuts if i not in (0, len(text)) and boundaries[i] == 0 and (i >= 5) and (len(text) - i >= 4)]
            if meaningful:
                targetrows = 2
        if targetrows == 1 and self.width(text, size) <= width:
            return ([text], [])
        widths = {}

        def measured(a, b):
            key = (a, b)
            if key not in widths:
                widths[key] = self.width(text[a:b], size)
            return widths[key]

        @lru_cache(None)
        def solve(a, rows):
            if a == len(text):
                return ((0, 0, 0, 0), (), ())
            if rows == 0:
                return None
            best = None
            for b in cuts:
                if b <= a:
                    continue
                if measured(a, b) > width + 0.001:
                    break
                if b < len(text) and len(text[a:b].strip()) < 3:
                    continue
                rest = solve(b, rows - 1)
                if rest is None:
                    continue
                iscut = b < len(text)
                tier = boundaries[b]
                short_tail = a > 0 and (not iscut) and (len(text[a:b].replace('%name%', '千寻').strip()) < 5)
                score = (rest[0][0] + int(iscut and tier == 2), rest[0][1] + int(iscut and tier == 1), rest[0][2] + int(len(text[a:b].strip()) < 5 and iscut and (tier == 2) or short_tail), rest[0][3] + 1)
                result = (score, (b,) + rest[1], ((a, b, tier),) + rest[2])
                if a == 0 and score[3] < targetrows:
                    continue

                def skipped_strong(ends):
                    return sum((boundaries[c] == 0 and c not in ends for c in cuts if a < c < len(text)))
                sentence_cuts = sum((text[c - 1] not in '。！？.!?」』”' for c in result[1][:-1]))
                key = (score[:2], skipped_strong(result[1]), score[2], sentence_cuts, score[3], tuple((-c for c in result[1])))
                if compact:
                    key = (score[:2], score[3], score[2], sentence_cuts, tuple((-c for c in result[1])))
                if best is None:
                    best = result
                else:
                    best_sentence_cuts = sum((text[c - 1] not in '。！？.!?」』”' for c in best[1][:-1]))
                    bestkey = (best[0][:2], skipped_strong(best[1]), best[0][2], best_sentence_cuts, best[0][3], tuple((-c for c in best[1])))
                    if compact:
                        bestkey = (best[0][:2], best[0][3], best[0][2], best_sentence_cuts, tuple((-c for c in best[1])))
                    if key < bestkey:
                        best = result
            return best
        best = solve(0, maxrows)
        if best is None:
            return (None, [])
        ends = list(best[1])
        lines = []
        start = 0
        fallback = []
        for end in ends:
            lines.append(text[start:end])
            if end < len(text) and boundaries[end] == 2:
                fallback.append({'offset': end, 'left': text[max(0, end - 14):end], 'right': text[end:end + 14]})
            start = end
        assert ''.join(lines) == text
        return (lines, fallback)

def source_contexts(raw, records):
    events = []
    clean = ''.join((trim_comment(line.rstrip('\r\n')).ljust(len(line.rstrip('\r\n'))) + line[len(line.rstrip('\r\n')):] for line in raw.splitlines(keepends=True)))
    for tag in TAG.finditer(clean):
        name = tag.group(1).lower()
        closing = tag.group(0).startswith('</')
        attrs = {m[1]: m[2] for m in ATTR.finditer(tag.group(0))}
        if name == 'monologue':
            kind = 'dialogue' if closing else 'monologue'
        elif name == 'mobilephone':
            kind = 'dialogue' if closing else 'mobilephone'
        elif name == 'mobilephoneend':
            kind = 'dialogue'
        elif name == 'textboxtype':
            kind = attrs.get('type', 'dialogue')
        elif name == 'moshistart':
            kind = 'ifdatetitle'
        elif name == 'moshititle':
            kind = 'dialogue'
        else:
            continue
        events.append((tag.start(), kind))
    result = {}
    j = 0
    state = 'book_dialogue' if records[0]['script'].startswith('book_') else 'dialogue'
    for r in sorted(records, key=lambda r: r['spans'][0]['start']):
        while j < len(events) and events[j][0] < r['spans'][0]['start']:
            state = events[j][1]
            j += 1
        result[r['id']] = state
    return result

def main():
    wrapper = Wrapper()
    records = json.loads((WORK / 'script_translation_frozen.json').read_text('utf8'))
    inventory = {r['path_id']: r for r in json.loads((WORK / 'textasset_inventory.json').read_text('utf8'))}
    groups = defaultdict(list)
    for r in records:
        groups[r['path_id']].append(r)
    configs = {'dialogue': (610, 3, 14), 'memory_dialogue': (610, 2, 16), 'monologue': (555, 15, 12), 'memory_monologue': (555, 12, 12), 'mobilephone': (276, 10, 13), 'ifdatetitle': (354, 4, 16), 'book_dialogue': (555, 13, 14)}
    overridespath = WORK / 'wrap_overrides.json'
    overrides = json.loads(overridespath.read_text('utf8')) if overridespath.exists() else {}
    planned = []
    overflow = []
    fallbacks = []
    counts = Counter()
    for groupindex, (pid, rr) in enumerate(groups.items()):
        raw = Path(inventory[pid]['path']).read_text('utf8')
        contexts = source_contexts(raw, rr)
        for r in rr:
            if r['role'] != 'body':
                continue
            kind = contexts[r['id']]
            config = configs.get(kind, configs['dialogue'])
            w, rows, size = config
            text = r['target']
            if r['id'] in overrides:
                lines = overrides[r['id']]
                assert ''.join(lines) == text
                fallback = []
                assert all((wrapper.width(line, size) <= w + 0.001 for line in lines))
                assert len(lines) <= rows
            elif kind == 'book_dialogue':
                lines = None
                fallback = []
                for needed in range(1, rows + 1):
                    lines, fallback = wrapper.wrap(text, w, needed, size, optional=False)
                    if lines is not None:
                        break
            else:
                lines, fallback = wrapper.wrap(text, w, rows, size, optional=kind != 'ifdatetitle')
            if lines is None:
                overflow.append({'record': r['id'], 'kind': kind, 'source': r['source'], 'target': text, 'config': config, 'total_width': wrapper.width(text, size)})
                continue
            for f in fallback:
                fallbacks.append({'record': r['id'], 'kind': kind, 'text': text, **f})
            planned.append({'record': r['id'], 'kind': kind, 'width': w, 'maxrows': rows, 'size': size, 'lines': lines, 'measured_widths': [wrapper.width(line, size) for line in lines], 'fallback': fallback})
            counts[kind] += 1
        if groupindex and groupindex % 100 == 0:
            print('scripts', groupindex, 'plans', len(planned), 'overflow', len(overflow), flush=True)
    save(WORK / 'script_layout_plan.json', planned)
    save(WORK / 'script_layout_overflow.json', overflow)
    save(WORK / 'script_layout_phrase_review.json', fallbacks)
    print('plans', len(planned), 'overflow', len(overflow), 'fallbacks', len(fallbacks), 'counts', dict(counts), flush=True)
    print('overflows', json.dumps(overflow[:10], ensure_ascii=False), flush=True)
    log(f'按最终字库度量完成首轮软换行计划{len(planned)}页；{len(overflow)}页需专项核对，{len(fallbacks)}处宽度迫使的短语断点进入复核清单。未使用行长平衡作为切句目标，全部已计划译文去换行一致。')
if __name__ == '__main__':
    main()
