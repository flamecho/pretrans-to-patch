raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_240286bcbd'))
sys.path.insert(0, _ptp_config.value('input_b2257b9e11'))
from revision_common import *
import gzip, re, struct, functools, collections
import jieba
from reviewed_phrase_breaks import PREFIXES, apply
from native_font_preview import read_rows, key
STRONG = set('。，！？!?')
OTHER = set('；：、;:')
CLOSE = set('。，！？；：、）》」』】〕〉％…—～,.!?;:)]}>”’')
OPEN = set('（《「『【〔〈([{<“‘')
DEPENDENT_RIGHT = set('的地得了着过吗呢吧啊呀哦嘛于和与及或而却便就才也都又仍正已还很更最不没把被将让给向从对为在以其所之')
DEPENDENT_LEFT = set('不没把被将让给向从对为在以与及或和之所很更最')
WIDTH = 815.0
MAX_ROWS = 3

def main():
    rows = json.loads(gzip.decompress((WORK / 'frozen-reviewed-messages.json.gz').read_bytes()))
    native = read_rows(WORK / 'full_fonts/KERNING.BIN')
    widths = {k: struct.unpack_from('<H', r, 8)[0] for k, r in native.items()}

    def advance(c):
        return widths.get(key(c), 36)

    def measure(raw, name='纮可纮可纮可'):
        text = raw.replace('&', name)
        chars = [c for c in text if c not in '#$@~^']
        if not chars:
            return 0.0
        return sum((advance(c) - 8 for c in chars)) + 8
    tokenizer = jieba.Tokenizer()
    tokenizer.tmp_dir = str(WORK)
    for r in rows:
        name = r['name_frozen'].replace('&', '纮可')
        if name and len(name) <= 12:
            tokenizer.add_word(name, 100000)
    for term in ('零崎纮可', '纮可', '壹园央助', '贰藤光', '肆形有比', '陆平崇树', '漆原景太郎', '无良木耶告', '利保子', '朋江', '耶告', '有比', '玖折', '漆原', '素山', '高等部', '中等部', '初等部', '学生会长', '学生会室', '生徒会', '第二图书馆', '七大不可思议', '体育祭', '数刀', '刻印数', '一天到晚', '一言既出', '驷马难追'):
        tokenizer.add_word(term, 200000)
    cache = {}
    audit = []
    fallbacks = []
    unresolved = []
    counts = collections.Counter()
    for r in rows:
        text = r['frozen']
        if text not in cache:
            visible = text.replace('#', '')
            boundaries = set()
            at = 0
            for word in tokenizer.cut(text, HMM=False):
                at += len(word)
                boundaries.add(at)
            protected = set()
            for m in re.finditer('&|[Ａ-Ｚａ-ｚ０-９]+|[零崎壹园贰藤肆形陆平漆原玖折]+&|……+|――+|——+', text):
                protected.update(range(m.start() + 1, m.end()))

            @functools.lru_cache(None)
            def partition(start, left):
                if measure(text[start:]) <= WIDTH:
                    return ((0, 0, 0), [text[start:]], [])
                if left == 1:
                    return None
                options = []
                for end in range(start + 1, len(text)):
                    segment = text[start:end]
                    if measure(segment) > WIDTH:
                        break
                    if end in protected:
                        continue
                    before = text[:end].rstrip('#')
                    after = text[end:].lstrip('#')
                    if not before or not after or before[-1] in OPEN or (after[0] in CLOSE):
                        continue
                    if before[-1] == '#' or after[0] == '#':
                        continue
                    if text[end - 1] == '#' or text[end] == '#':
                        continue
                    previous, nextc = (before[-1], after[0])
                    if previous in STRONG:
                        tier = 0
                    elif previous in OTHER:
                        tier = 1
                    elif previous in '…—―' and len(before) >= 2 and (before[-2] == previous):
                        if nextc in '啊呀哦嗯唔呜呃哎':
                            continue
                        tier = 1
                    elif end in boundaries and previous not in DEPENDENT_LEFT and (nextc not in DEPENDENT_RIGHT):
                        tier = 2
                    else:
                        continue
                    if len(segment.replace('#', '')) < 4:
                        continue
                    tail = partition(end, left - 1)
                    if tail is None:
                        continue
                    score = (tail[0][0] + int(tier == 2), tail[0][1] + int(tier == 1), tail[0][2] + int(measure(segment) < 112))
                    options.append((score, -end, [segment] + tail[1], [(end, tier)] + tail[2]))
                if not options:
                    return None
                best = min(options, key=lambda v: (v[0], v[1]))
                return (best[0], best[2], best[3])
            plan = partition(0, MAX_ROWS)
            cache[text] = plan
        else:
            plan = cache[text]
        if plan is None:
            unresolved.append({'ordinal': r['ordinal'], 'file': r['file'], 'text': text, 'width': measure(text)})
            continue
        lines = apply(text, PREFIXES[r['ordinal']]) if r['ordinal'] in PREFIXES else plan[1]
        assert ''.join(lines) == text
        assert len(lines) <= MAX_ROWS and all((measure(line) <= WIDTH for line in lines)), (r['ordinal'], lines, [measure(s) for s in lines])
        out = '\\'.join(lines)
        assert out.replace('\\', '') == text
        cuts = plan[2]
        if r['ordinal'] in PREFIXES:
            cuts = []
            position = 0
            for line in lines[:-1]:
                position += len(line)
                last = line.rstrip('」』）】')[-1]
                cuts.append((position, 0 if last in STRONG else 1 if last in OTHER or last in '…—―' else 2))
        counts['evaluated_over_15'] += len(text.replace('#', '')) > 15
        counts['changed_pages'] += out != r['baseline']
        counts['soft_wraps'] += len(lines) - 1
        counts['rows_' + str(len(lines))] += 1
        if any((t == 2 for _, t in cuts)):
            fallbacks.append({'ordinal': r['ordinal'], 'file': r['file'], 'frozen': text, 'lines': lines, 'cuts': cuts, 'widths': [measure(s) for s in lines], 'native_source': r['text'], 'baseline': r['baseline']})
            fallbacks[-1]['contextually_reviewed'] = r['ordinal'] in PREFIXES
        r['wrapped'] = out
        audit.append({'ordinal': r['ordinal'], 'file': r['file'], 'mode': r['mode'], 'lines': lines, 'widths': [measure(s) for s in lines], 'widths_given_name_6': [measure(s, '纮可纮可纮可') for s in lines], 'widths_default_name': [measure(s, '纮可') for s in lines], 'cuts': cuts, 'flattened_unchanged': True, 'source_soft_breaks': r['text'].count('\\')})
    save(REPORT / 'layout-unresolved.json', unresolved)
    save(REPORT / 'layout-phrase-fallback-review.json', fallbacks)
    save(REPORT / 'layout-plan-summary.json', {'counts': dict(counts), 'unresolved': len(unresolved), 'phrase_fallback_pages': len(fallbacks), 'native_metrics': {'ordinary_x': 115, 'ordinary_y': 414, 'glyph_quad_height': 36, 'ordinary_tracking': -8, 'line_pitch': 43, 'viewport': [960, 544], 'native_horizontal_bound': 845, 'release_width': WIDTH, 'release_right_edge': 115 + WIDTH, 'release_width_note': '原生逻辑视口右界960、文字原点115，硬上限845；本包保留30逻辑像素右侧余量，采用815发布预算。这是保守发布宽度，不伪称取到了序列化文本框精确内边距。', 'row_capacity_note': '字体36高、y起点414-10=404，三行最下边526<544，四行569超视口；回顾准备器0x33434最多保留三行。', 'native_function_evidence': ['0xacd3c', '0xac7bc', '0xd9cc0', '0xd9244', '0xd9a2c', '0x33434'], 'native_auto_wrap': False, 'default_given_name': '纮可', 'runtime_custom_name_bound_verified': False, 'release_custom_name_budget': 6, 'maximum_glyph_advance': 36, 'name_budget_evidence': _ptp_config.value('text_data_d53b49e693')}, 'policy': 'Only width-forced semantic wrapping; punctuation before local phrase boundaries, no line balancing; 15-character review trigger; maximum three rows; native controls/pages unchanged', 'runtime_tested': False})
    with gzip.open(WORK / 'layout-audit.json.gz', 'wt', encoding='utf8') as stream:
        json.dump(audit, stream, ensure_ascii=False)
    if unresolved:
        raise ValueError(f'{len(unresolved)} pages need contextual wrap review')
    (WORK / 'wrapped-reviewed-messages.json.gz').write_bytes(gzip.compress(json.dumps(rows, ensure_ascii=False, separators=(',', ':')).encode('utf8'), mtime=0))
    print(json.dumps({'counts': dict(counts), 'phrase_fallback_pages': len(fallbacks), 'unresolved': len(unresolved)}, ensure_ascii=False))
if __name__ == '__main__':
    main()
