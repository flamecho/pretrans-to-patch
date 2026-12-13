"""Punctuation-first soft physical newlines using proven native FNT metrics."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
import collections
from functools import lru_cache
import json
import re
import sys
from hyakki_intake import REPORT, WORK, progress, save_json, save_jsonl, sha256
import hyakki_font_preview as fonts
from hyakki_native_analysis import CODE, cstring
import struct
sys.path.insert(0, str(WORK / 'python_deps'))
import jieba
import jieba.posseg
TAG = re.compile('\\[f size="(\\d+)"\\]|\\[/f\\]|\\[print value="firstname"\\]')
NAME = '[print value="firstname"]'
FORBIDDEN_START = set('、。，．・？！゛゜ヽヾゝゞ々ー～）］｝」』〕〉》】〟’”ぁぃぅぇぉっゃゅょゎァィゥェォヵヶッャュョヮ,.;:!?，；：…—―⋯')
OPEN_END = set('（［｛「『〈《【〔〖〘〚([{“‘')
PRIMARY = set('。！？!?，,')
SECONDARY = set('；：、;:')
CLOSING_CLUSTER = set('。！？!?，,；：、;:…⋯」』）】》〉”’')
CONNECTORS = {'但是', '不过', '所以', '因为', '虽然', '既然', '如果', '要是', '那么', '而且', '并且', '只是', '毕竟', '于是', '结果', '到底', '其实', '原来', '甚至', '已经', '还是', '总是', '总觉得', '一边', '为了', '只要', '只有', '不管', '无论', '尽管', '就算', '即使', '若是', '等到', '我们', '你们', '他们', '她们', '自己', '却', '又', '也', '就', '才', '还', '再', '便', '更', '在', '对', '把', '被', '让', '给', '向', '从'}
BAD_END = set('的地得把被让将与和及或只没不很最太第这那一二三四五六七八九十几每该所为由向从于比对给跟因以应已便')
WIDTH = {'togaki': 356, 'kyara': 328, 'heroine': 328, 'monologue': 328, 'minigameR': 286, 'minigameL': 286}
REVIEWED_PUNCTUATION = {}
NATIVE_HANGING = {cstring(struct.unpack_from('<I', CODE, 1380608 + i * 4)[0]) for i in range(54)}

@lru_cache(maxsize=None)
def metric(size, cp):
    result = []
    for face in 'abcd':
        path = next((WORK / 'build/font_members').glob(f'*/font{size}{face}.fnt'))
        glyph = font(size, face)['glyphs'][cp]
        result.append(glyph['advance'])
    return max(result)

@lru_cache(maxsize=None)
def font(size, face):
    path = next((WORK / 'build/font_members').glob(f'*/font{size}{face}.fnt'))
    return fonts.read_fnt(path.read_bytes())

def atoms(text: str, name_length: int=7):
    result = []
    cursor = 0
    size = 14
    while cursor < len(text):
        match = TAG.match(text, cursor)
        if match:
            if match.group() == NAME:
                result.append({'text': NAME, 'plain': '名', 'start': cursor, 'end': match.end(), 'size': size, 'width': metric(size, ord('忧')) * name_length})
            else:
                size = 14 if match.group() == '[/f]' else {'100': 14, '150': 21, '200': 28}[match.group(1)]
            cursor = match.end()
        else:
            c = text[cursor]
            assert c not in '\r\n', ('Input must be frozen flattened wording', text)
            result.append({'text': c, 'plain': c, 'start': cursor, 'end': cursor + 1, 'size': size, 'width': metric(size, ord(c))})
            cursor += 1
    return result

def native_fits(units, width, hanging):
    pen = 0
    for unit in units:
        pen += unit['width']
        allowance = hanging if unit['plain'] in NATIVE_HANGING else 0
        if pen > width + allowance:
            return False
    return True

def protected_terms():
    rows = [json.loads(line) for line in (REPORT / 'script_display_label_inventory.jsonl').read_text(encoding='utf-8').splitlines()]
    terms = _ptp_config.value('terms_5b4bf98761')
    for row in rows:
        if row['kind'] == 'nameplate':
            terms.add(row['translation'].replace(' ', ''))
            terms.update(row['translation'].split())
    for term in terms:
        jieba.add_word(term, freq=100000)
    return sorted((term for term in terms if len(term) >= 2))

def phrase_candidates(units, terms):
    plain = ''.join((unit['plain'] for unit in units))
    prohibited = set()
    for term in terms:
        for match in re.finditer(re.escape(term), plain):
            prohibited.update(range(match.start() + 1, match.end()))
    words = list(jieba.posseg.cut(plain))
    offsets = []
    cursor = 0
    for word in words:
        cursor += len(word.word)
        offsets.append(cursor)
    strong, weak = (set(), set())
    for index, end in enumerate(offsets[:-1]):
        if end in prohibited or end <= 0 or end >= len(units):
            continue
        before, after = (words[index], words[index + 1])
        if units[end]['plain'] in FORBIDDEN_START or units[end - 1]['plain'] in OPEN_END | BAD_END:
            continue
        if units[end - 1]['plain'] in '…—―⋯' or units[end]['plain'] in '…—―⋯':
            continue
        if before.flag.startswith('v') and after.flag.startswith(('n', 'r')):
            continue
        if before.flag in {'m', 'q', 'p', 'u', 'uj', 'ul', 'd', 'b'}:
            continue
        if before.flag.startswith(('n', 'a')) and after.flag.startswith('n'):
            continue
        weak.add(end)
        if after.word in CONNECTORS or before.word.endswith(('的时候', '的话', '之后', '之前', '以后', '以前', '为止', '而已', '一样', '似的')):
            strong.add(end)
        elif before.flag.startswith(('n', 'r')) and after.flag.startswith(('v', 'd')):
            strong.add(end)
    return (strong, weak)

def line_budget(lines):
    heights = [max((unit['size'] for unit in row), default=14) for row in lines]
    return len(lines) <= 4 and sum(heights) + max(0, len(heights) - 1) <= 68

def wrap(row, terms, overrides):
    text = row['translation']
    if row['kind'] == 'choice':
        return {**row, 'wrapped': text, 'breaks': [], 'layout_kind': 'single_line_choice', 'assessed_over_15': len(text) > 15}
    window = row['attrs']['window']
    width = WIDTH[window]
    hanging = 28 if window in {'kyara', 'heroine', 'monologue'} else 0
    units = atoms(text)
    if row['identity'] in overrides:
        proposed = overrides[row['identity']]
        assert proposed.replace('\n', '') == text
        cuts = []
        pos = 0
        for part in proposed.split('\n')[:-1]:
            pos += len(part)
            ends = [i + 1 for i, unit in enumerate(units) if unit['end'] == pos]
            assert len(ends) == 1, (row['identity'], part, pos)
            cuts.append((ends[0], 'manual_context_review'))
    else:
        cuts = []
        start = 0
        while not native_fits(units[start:], width, hanging):
            maximum = start
            while maximum < len(units) and native_fits(units[start:maximum + 1], width, hanging):
                maximum += 1
            candidates = [i for i in range(start + 1, maximum + 1) if i < len(units) and units[i]['plain'] not in FORBIDDEN_START and (units[i - 1]['plain'] not in OPEN_END)]

            def preceding_punctuation(i):
                cluster = []
                while i > start and units[i - 1]['plain'] in CLOSING_CLUSTER:
                    i -= 1
                    cluster.append(units[i]['plain'])
                return set(cluster)
            explicit = set(REVIEWED_PUNCTUATION.get(row['identity'], []))
            primary = [i for i in candidates if preceding_punctuation(i) & PRIMARY or units[i - 1]['end'] in explicit]
            secondary = [i for i in candidates if preceding_punctuation(i) & SECONDARY]
            if primary:
                cut, reason = (max(primary), 'primary_punctuation')
            elif secondary:
                cut, reason = (max(secondary), 'secondary_punctuation')
            else:
                strong, weak = phrase_candidates(units[start:], terms)
                strong = [start + i for i in strong if start + i in candidates]
                weak = [start + i for i in weak if start + i in candidates]
                if strong:
                    cut, reason = (max(strong), 'phrase_syntax_candidate')
                elif weak:
                    cut, reason = (max(weak), 'phrase_word_candidate')
                else:
                    assert candidates, (row['identity'], 'No admissible boundary', text)
                    cut, reason = (max(candidates), 'needs_manual_phrase_boundary')
            assert cut > start
            cuts.append((cut, reason))
            start = cut
    positions = {units[cut - 1]['end'] for cut, _ in cuts}
    wrapped = ''.join((c + ('\n' if i + 1 in positions else '') for i, c in enumerate(text)))
    assert wrapped.replace('\n', '') == text
    lines = []
    start = 0
    for end in [cut for cut, _ in cuts] + [len(units)]:
        lines.append(units[start:end])
        start = end
    assert all(lines)
    assert all((native_fits(line, width, hanging) for line in lines)), row['identity']
    line_text = [''.join((unit['plain'] for unit in line)) for line in lines]
    assert all((line[0] not in FORBIDDEN_START for line in line_text[1:])), row['identity']
    return {**row, 'wrapped': wrapped, 'breaks': [{'after_atom': cut, 'reason': reason, 'raw_position': units[cut - 1]['end']} for cut, reason in cuts], 'line_widths': [sum((u['width'] for u in line)) for line in lines], 'line_heights': [max((u['size'] for u in line)) for line in lines], 'width': width, 'hanging_allowance': hanging, 'max_rows': 4, 'max_height': 68, 'name_stress_characters': 7, 'fits_page': line_budget(lines), 'layout_kind': 'native_physical_soft_newline', 'assessed_over_15': len(units) > 15}

def main():
    review_path = WORK / 'sources/layout_reviewed_punctuation.json'
    if review_path.exists():
        REVIEWED_PUNCTUATION.update(json.loads(review_path.read_text(encoding='utf-8')))
    pending = json.loads((REPORT / 'translation_control_review_pending.json').read_text(encoding='utf-8'))
    assert not pending
    rows = [json.loads(line) for line in (REPORT / 'translation_wording_prepared.jsonl').read_text(encoding='utf-8').splitlines()]
    frozen = REPORT / 'frozen_translation_wording.jsonl'
    data = (REPORT / 'translation_wording_prepared.jsonl').read_bytes()
    if frozen.exists():
        assert frozen.read_bytes() == data, 'Do not silently replace frozen wording'
    else:
        frozen.write_bytes(data)
    save_json(REPORT / 'frozen_translation_wording_manifest.json', {'file': str(frozen), 'bytes': len(data), 'sha256': sha256(data), 'records': len(rows), 'donor_provenance': 'Deepseek-V3-250324 unproofread supplied database; explicit direct supplements and source-based corrections recorded separately.'})
    terms = protected_terms()
    save_json(REPORT / 'layout_protected_terms.json', terms)
    override_path = WORK / 'sources/layout_context_overrides.json'
    overrides = json.loads(override_path.read_text(encoding='utf-8')) if override_path.exists() else {}
    result = []
    for index, row in enumerate(rows):
        result.append(wrap(row, terms, overrides))
        if index and index % 4000 == 0:
            print('Laid out', index, '/', len(rows), flush=True)
    save_jsonl(REPORT / 'translation_layout_working.jsonl', result)
    review = [row for row in result if not row.get('fits_page', True) or any(('phrase' in cut['reason'] for cut in row['breaks']))]
    save_json(REPORT / 'layout_context_review_pending.json', review)
    summary = {'records': len(result), 'wrapped_messages': sum((bool(row['breaks']) for row in result)), 'assessed_over_15': sum((row['assessed_over_15'] for row in result)), 'break_kinds': dict(collections.Counter((cut['reason'] for row in result for cut in row['breaks']))), 'page_overflows': sum((not row.get('fits_page', True) for row in result)), 'phrase_or_capacity_review_records': len(review), 'flattened_wording_unchanged': True, 'native_soft_break': "Physical LF in MESSAGE text; BR commands are ignored by this build's original MESSAGE consumer.", 'runtime_tested': False}
    save_json(REPORT / 'translation_layout_summary.json', summary)
    progress(f"完成{len(result)}条文本的度量排版；{summary['wrapped_messages']}条插入物理软换行，{summary['page_overflows']}条需容量复核，{len(review)}条需自然短语/页高上下文复核；去换行后正文全部保持冻结译文不变。")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
