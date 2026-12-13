"""Width-driven semantic soft wrapping of frozen text; no wording changes."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections
import json
import logging
import re
import struct
import jieba
from native_font import NativeFont
from project_io import WORK, progress, save_json, sha
TOKEN = re.compile('#NAME\\[[12]\\]|…+|—+|[A-Za-z0-9]+(?:[ -][A-Za-z0-9]+)*|.', re.S)
NO_START = set('，。！？；：、…—」』）》】〕〉,.;:!?%％～~')
NO_END = set('「『（(《【〔〈')
STRONG = set('。！？!?；;')
MEDIUM = set('，、：,:')

def kerning(font):
    """NX KRNG: u32 first count; u32 char/relative offset; u32 second count;
    u32 char, signed16 adjustment, u16 zero. Assert the whole section closes.
    """
    tables = [font.data[o:o + n] for t, o, n in font.blocks if t == 'KRNG']
    assert len(tables) == 1
    b = tables[0]
    count = struct.unpack_from('<I', b, 8)[0]
    result, intervals = ({}, [])
    for i in range(count):
        c, offset = struct.unpack_from('<II', b, 12 + i * 8)
        pos = 8 + offset
        n = struct.unpack_from('<I', b, pos)[0]
        intervals.append((pos, pos + 4 + n * 8))
        for j in range(n):
            other, adjustment, zero = struct.unpack_from('<IhH', b, pos + 4 + j * 8)
            assert zero == 0
            result[chr(c), chr(other)] = adjustment
    assert intervals[0][0] == 12 + count * 8
    assert all((a[1] == z[0] for a, z in zip(intervals, intervals[1:])))
    assert intervals[-1][1] == len(b)
    return result

class Metrics:

    def __init__(self, font):
        self.font = font
        self.kern = kerning(font)
        self.m = {c: font.metrics[i] for c, i in font.cmap.items()}
        self.han_right = max((left + width - advance for c, (left, width, advance) in self.m.items() if 13312 <= ord(c) <= 40959))
        self.han_left = min((left for c, (left, _, _) in self.m.items() if 13312 <= ord(c) <= 40959))

    def width(self, text, name_length=5, scale=1, spacing=0):
        pen, minimum, maximum, prev, count = (0, 0, 0, None, 0)
        for token in TOKEN.findall(text):
            if token.startswith('#NAME['):
                if count:
                    pen += spacing
                minimum = min(minimum, pen + self.han_left * scale)
                maximum = max(maximum, pen + (name_length * 47 + self.han_right) * scale)
                pen += name_length * 47 * scale + (name_length - 1) * spacing
                count += name_length
                prev = None
            else:
                for c in token:
                    assert c not in '\r\n' and c in self.m, c
                    left, width, advance = self.m[c]
                    if count:
                        pen += spacing
                    if prev:
                        pen += self.kern.get((prev, c), 0) * scale
                    minimum = min(minimum, pen + left * scale)
                    maximum = max(maximum, pen + (left + width) * scale)
                    pen += advance * scale
                    maximum = max(maximum, pen)
                    prev = c
                    count += 1
        return maximum - minimum

def punctuation_boundary(text, end):
    left = text[:end]
    core = left.rstrip('」』）)》】〕〉"\'')
    if core and core[-1] in STRONG | MEDIUM:
        return 'punctuation'
    if core and core[-1] in '…—':
        preceding = core.rstrip('…—')
        if preceding and preceding[-1] not in NO_END | set('的地得把被与和及'):
            return 'suspension'
    return None

def semantic_wrap(body, metrics, width=1270):
    assert '\n' not in body and '\r' not in body
    if metrics.width(body) <= width:
        return (body, [])
    result, decisions = ([], [])
    remaining = body
    while metrics.width(remaining) > width:
        legal = []
        for m in TOKEN.finditer(remaining):
            end = m.end()
            if end >= len(remaining) or remaining[end] in NO_START or remaining[end - 1] in NO_END:
                continue
            if metrics.width(remaining[:end]) <= width:
                legal.append(end)
        assert legal, body
        punct = [i for i in legal if punctuation_boundary(remaining, i)]
        if punct:
            split = punct[-1]
            why = 'contextual ellipsis/dash pause within native width' if punctuation_boundary(remaining, split) == 'suspension' else 'rightmost semantic punctuation within native width'
        else:
            words = {end for _, _, end in jieba.tokenize(remaining)}
            options = [i for i in legal if i in words]
            assert options, remaining
            split, why = (options[-1], 'natural lexical boundary; no suitable punctuation fits')
        a, b = (remaining[:split], remaining[split:])
        assert b[0] not in NO_START and a[-1] not in NO_END
        decisions.append({'before': a, 'after': b, 'reason': why, 'width': metrics.width(a)})
        result.append(a)
        remaining = b
    result.append(remaining)
    wrapped = '\n'.join(result)
    assert wrapped.replace('\n', '') == body
    return (wrapped, decisions)

def main():
    font = NativeFont((WORK / 'build/font/main.bffnt').read_bytes())
    metrics = Metrics(font)
    jieba.setLogLevel(logging.WARNING)
    names = json.loads((WORK / 'analysis/text_plan/reviewed_names.json').read_text(encoding='utf-8'))
    for name in names.values():
        if name and '#' not in name:
            jieba.add_word(name, freq=100000)
    for term in ['绮龙先生', '千影先生', '社交网络', '室内装饰', '这一点', '体无完肤', '不可思议', '奶油满满布丁蛋糕']:
        jieba.add_word(term, freq=100000)
    rows, fallbacks, counts = ([], [], collections.Counter())
    widths, default_widths = ([], [])
    for line in (WORK / 'analysis/text_plan/wording_frozen.jsonl').open(encoding='utf-8'):
        row = json.loads(line)
        body = row['translation_body']
        if row['kind'] == 'option':
            actual = metrics.width(body, scale=48 / 56)
            assert actual <= 858, (row['line'], actual, body)
            wrapped, decisions = (body, [])
            counts['options_fit_narrow_choice'] += 1
        else:
            wrapped, decisions = semantic_wrap(body, metrics)
            max_width = max((metrics.width(part) for part in wrapped.split('\n')))
            assert max_width <= 1270
            assert len(wrapped.split('\n')) <= 4, (row['line'], wrapped)
            widths.append(max_width)
            default_widths.append(max((metrics.width(part, name_length=2) for part in wrapped.split('\n'))))
        assert wrapped.replace('\n', '') == body
        row.update(wrapped_body=wrapped, soft_wrap_decisions=decisions)
        rows.append(row)
        counts[f"{row['kind']}_{wrapped.count(chr(10)) + 1}_lines"] += 1
        counts['over_15_evaluated'] += int(len(body.replace('#NAME[1]', '立花').replace('#NAME[2]', '夏美')) > 15)
        if decisions:
            counts['wrapped_records'] += 1
        for d in decisions:
            counts[d['reason']] += 1
            if 'lexical' in d['reason']:
                fallbacks.append({'line': row['line'], 'source': row['source_body'], 'flat': body, 'wrapped': wrapped, **d})
    out = WORK / 'analysis/layout'
    out.mkdir(parents=True, exist_ok=True)
    with (out / 'wrapped.jsonl').open('w', encoding='utf-8') as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
    save_json(out / 'phrase_boundary_review.json', fallbacks)
    save_json(out / 'audit.json', {'rows': len(rows), 'counts': dict(counts), 'maximum_line_width_five_character_names': max(widths), 'maximum_line_width_default_names': max(default_widths), 'flattened_wording_equal': True, 'macros_atomic': True, 'page_boundaries_unchanged': True, 'runtime_tested': False, 'font_sha256': sha(font.data), 'kerning_pairs': len(metrics.kern), 'geometry_evidence': {'native_maintext': 'HUDT_MainText resolved at 0xc6e4; stored at entity+0x50; 0xce2c calls TextBox setter0x4d2480, which allocates text/set-string without writing geometry', 'layout': 'advUI.nxonnx32.jaJP.bea/layout/advUI.lyt/blyt/UI_Parts_MainText.bflyt:MainText', 'size': [1270, 299], 'font_size': [56, 60], 'character_spacing': 0, 'line_spacing': 0, 'scale': [1, 1], 'font_native_cell': [56, 60], 'font_line_feed': 60, 'formula': 'sum advance*(fontSizeX/56) + kerning + spacing; include final bearing/ink overhang; each name macro independently tested at five Han characters', 'choice_conservative_size': [858, 69], 'choice_font_size': [48, 49.5]}})
    progress(f"软换行初检完成：{len(rows)}行扁平正文完全一致，{counts['wrapped_records']}条按1270原生宽度分行，{len(fallbacks)}处分行需短语复核；{counts['options_fit_narrow_choice']}选项均适配原单行框，五字自定义姓名度量已计入。")
    print(json.dumps(dict(counts), ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
