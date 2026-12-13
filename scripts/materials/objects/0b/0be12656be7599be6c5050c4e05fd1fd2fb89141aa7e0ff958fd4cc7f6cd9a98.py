"""Wording-preserving semantic soft wraps with native byte and glyph budgets."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import collections
import hashlib
import json
import re
import sys
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK / 'pydeps'))
import jieba
from native_font import inspect_lfd
from inspect_native import unpack_lzss
from build_font import encode
from intake import REPORT, record
TOKENS = re.compile('@(?:Vs\\d{2}|Y\\d{4}|[LIPSK])')
HARD = re.compile('(@(?:Y\\d{4}|[IPSK]))')
MACRO = re.compile('(@Vs\\d{2})')
PUNCT = set('，。！？；：、,.!?;:）】》」』”’')
NO_START = set('，。！？；：、,.!?;:）】》」』”’…—')
NO_END = set('（【《「『“‘')

def main():
    frozen_bytes = (WORK / 'translation_ledger.json').read_bytes()
    ledger = json.loads(frozen_bytes)['records']
    scripts = json.loads((WORK / 'yox_parsed.json').read_text('utf-8'))
    mapping = json.loads((WORK / 'glyph_map.json').read_text('utf-8'))
    font = inspect_lfd(unpack_lzss((WORK / 'build/font_v1/MIDDLE.HFD').read_bytes()))
    advances = {c: sum(font['records'][v['glyph_id']][1:4]) for c, v in mapping.items()}
    advances[' '] = 8
    native_metrics = WORK / 'native_advances.json'
    if native_metrics.exists():
        advances.update(json.loads(native_metrics.read_text('utf-8')))
    max_name_advance = 5 * max((advances[c] for c in mapping if mapping[c]['original'] and (not 57344 <= ord(c) <= 63743)))
    overrides = {}
    for path in sorted(WORK.glob('phrase_wrap_overrides_v*.json')):
        for row in json.loads(path.read_text('utf-8')):
            overrides[row['text']] = row['left']
    print('Name upper advance', max_name_advance)

    def size(text):
        parts = MACRO.split(text)
        return (sum((10 if MACRO.fullmatch(x) else len(encode(x, mapping)) for x in parts)), sum((max_name_advance if MACRO.fullmatch(x) else sum((advances[c] for c in x)) for x in parts)))
    for word in ['阳介', '拓斗', '裕二', '和树', '甘粕', '石寺长官', '费尔南德斯', '里肯巴克', '暗夜飞行音符', '试胆大会', '学园祭', '演唱会', '拟似战斗型', '噪声渲染器', '麻黄', "Odd-I's", "Nightfly O'Note"]:
        jieba.add_word(word, 100000)

    def word_boundaries(text):
        cursor = 0
        result = set()
        for piece in MACRO.split(text):
            words = [piece] if MACRO.fullmatch(piece) else list(jieba.cut(piece, HMM=False))
            for word in words:
                cursor += len(word)
                result.add(cursor)
        return result
    decisions = []

    def wrap(text, width):
        text = text.replace('@L', '')
        result = []
        while text:
            if size(text)[0] <= 42 and size(text)[1] <= width:
                result.append(text)
                break
            atoms = re.findall("@Vs\\d{2}|[A-Za-z0-9]+(?:['’\\-][A-Za-z0-9]+)*|[.…—]+|.", text)
            cut_positions = []
            cursor = 0
            for atom in atoms:
                cursor += len(atom)
                if size(text[:cursor])[0] <= 42 and size(text[:cursor])[1] <= width:
                    if cursor < len(text) and text[cursor] not in NO_START and (text[cursor - 1] not in NO_END):
                        cut_positions.append(cursor)
                else:
                    break
            assert cut_positions, (text, width)
            punctuation = [i for i in cut_positions if text[i - 1] in PUNCT]
            if text in overrides:
                cut, why = (len(overrides[text]), 'direct_semantic_phrase_review')
                assert cut in cut_positions, (text, cut, width)
            elif punctuation:
                cut, why = (punctuation[-1], 'last_fitting_punctuation')
            else:
                boundaries = word_boundaries(text)
                natural = [i for i in cut_positions if i in boundaries]
                assert natural, (text, 'no natural word boundary')
                cut, why = (natural[-1], 'word_boundary_needs_phrase_review')
            decisions.append({'text': text, 'left': text[:cut], 'right': text[cut:], 'reason': why})
            result.append(text[:cut])
            text = text[cut:]
        return '@L'.join(result)
    contexts = collections.defaultdict(set)
    for script in scripts:
        mode = 'ADV'
        commander = '/TR_01_CM_' in script['path'] and (not script['path'].endswith('TR_01_CM_000.SCE'))
        for i, command in enumerate(script['instructions']):
            args = command['args']
            if command['opcode'] == 30 and len(args) == 2:
                raw = next((r['text'] for r in script['string_refs'] if r['value_code_offset'] == args[0]['value_code_offset']), None)
                if raw == '':
                    if args[1]['value'] in (2, 4, 6):
                        mode = 'ADV'
                    elif args[1]['value'] in (8, 10):
                        mode = 'NOVEL'
                    elif args[1]['value'] == 51:
                        commander = False
            if command['opcode'] == 1 and args[0]['value'] == 227:
                previous = script['instructions'][i - 1]
                if previous['opcode'] == 3:
                    value = previous['args'][0]['value']
                    if value in (0, 1):
                        mode = {0: 'ADV', 1: 'NOVEL'}[value]
            if command['opcode'] == 1 and args[0]['value'] == 228:
                previous = script['instructions'][i - 1]
                if previous['opcode'] == 4 and previous['args'][0]['kind'] == 1:
                    action = previous['args'][0]['value']
                    if action in (1, 2):
                        commander = action == 1
            if command['opcode'] == 63:
                contexts[script['path'], args[0]['value']].add('COMMANDER' if commander and mode != 'NOVEL' else mode)
    results = []
    failures = []
    for row in ledger:
        target = row['target_frozen']
        modes = sorted(contexts.get((row['file'], row['pool_offset']), {'LABEL'}))
        width = 333 if 'COMMANDER' in modes else 411 if modes == ['NOVEL'] else 366
        if modes == ['LABEL']:
            rendered = target
        else:
            parts = HARD.split(target)
            rendered_parts = []
            for part in parts:
                if HARD.fullmatch(part):
                    rendered_parts.append(part)
                elif part.startswith('@L') and rendered_parts and rendered_parts[-1].startswith('@Y'):
                    rendered_parts.append('@L' + wrap(part[2:], width))
                else:
                    rendered_parts.append(wrap(part, width))
            rendered = ''.join(rendered_parts)
        assert rendered.replace('@L', '') == target.replace('@L', ''), row
        metrics = []
        for page in rendered.split('@P'):
            if not page:
                continue
            option_lines = []
            for line in page.split('@L'):
                visible = re.sub('@(?:Y\\d{4}|[IPSK])', '', line)
                if visible:
                    metrics.append({'text': visible, 'bytes_worst_name': size(visible)[0], 'advance_worst_name': size(visible)[1]})
                    option_lines.append(visible)
            budget = 12 if modes == ['NOVEL'] else 3
            if '@S' not in page and modes != ['LABEL'] and (len(option_lines) > budget):
                failures.append({'file': row['file'], 'pool_offset': row['pool_offset'], 'modes': modes, 'lines': len(option_lines), 'budget': budget, 'source': row['source_raw'], 'target': rendered})
        if modes != ['LABEL']:
            assert all((r['bytes_worst_name'] <= 42 and r['advance_worst_name'] <= width for r in metrics))
        results.append({**row, 'target_wrapped': rendered, 'modes': modes, 'width': width, 'metrics': metrics})
    report = {'status': 'LAYOUT_REVIEW_REQUIRED' if failures else 'PASS_STATIC_LAYOUT', 'frozen_ledger_sha256': hashlib.sha256(frozen_bytes).hexdigest(), 'rows': len(results), 'native_byte_limit': 42, 'line_pitch': 20, 'pixel_right_boundary': 480, 'body_origins': {'ADV': [102, 206], 'COMMANDER': [135, 202], 'NOVEL': [57, 24]}, 'local_line_origin_x': 12, 'max_name_bytes_each': 10, 'max_name_advance_each': max_name_advance, 'layout_only_flattened_identity': True, 'runtime_tested': False, 'over_budget_pages': failures, 'native_evidence': ['0x5ED80 line parser; 0x5EF84..0x5EF94 42-byte cap', '0xAD5D8 body object at +0xC; 0xAD638 name object at +0x10', '0xAB010 body position; 0xABBE4 X=12 and row pitch 20', '0x919EC and 0x91BF4 both name-entry byte lengths <10']}
    (WORK / 'translation_layout.json').write_text(json.dumps({'report': report, 'records': results}, ensure_ascii=False, indent=2), 'utf-8')
    (REPORT / '排版初检_v1.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), 'utf-8')
    unique = {json.dumps(r, ensure_ascii=False): r for r in decisions}
    (WORK / 'wrap_decisions.json').write_text(json.dumps(list(unique.values()), ensure_ascii=False, indent=2), 'utf-8')
    print({k: v for k, v in report.items() if k not in ('over_budget_pages', 'native_evidence')})
    print('Over-budget pages', len(failures), 'Unique wrap decisions', len(unique))
    record(f'软换行初稿已生成{len(results)}处，逐行同时度量原生字形advance和42字节上限，按姓名输入10字节上限预算动态姓名；中文正文去软换行完全一致。仍有{len(failures)}页超过对应行预算，继续逐项处理，不封为通过。')
if __name__ == '__main__':
    main()
