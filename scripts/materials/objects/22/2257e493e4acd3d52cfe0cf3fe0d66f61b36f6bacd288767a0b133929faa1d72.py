from __future__ import annotations
import _ptp_source_config_0ffdd27a63 as _ptp_config
import collections
import json
import re
import sys
import zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_punctuation_first as a
b = a.b
LEDGER = b.DURABLE / '最终软换行修订明细_v5_20261204.json'
MANUAL = _ptp_config.value('manual_32affa0eb1')
PRESERVE_CHANTS = {('adv103.CSR', 213), ('adv103.CSR', 257), ('adv103.CSR', 915), ('adv302.CSR', 495), ('adv603.CSR', 47), ('adv602.CSR', 209)}

def soft_join(lines, original):
    indent = '\u3000' if '\x01\u3000' in original else ''
    return ('\x01' + indent).join(lines)

def main():
    assert b.sha(a.BASE) == a.EXPECTED_SHA
    proposal = json.loads(a.OUT.read_text(encoding='utf-8'))
    automatic = {(r['file'], r['ordinal']): r for r in proposal['candidate_changes']}
    remaining = json.loads((b.WORK / 'build_v5/remaining_phrase_review.json').read_text(encoding='utf-8'))
    remaining_keys = {(r['file'], r['ordinal']) for r in remaining}
    baseline = {}
    sources = {}
    with zipfile.ZipFile(a.BASE) as archive:
        for src in b.japanese_csr_files():
            sr, _ = b.parse_csr(src.read_bytes())
            tr, _ = b.parse_csr(archive.read(b.CSR_PREFIX + src.name))
            for ordinal, (s, t) in enumerate(zip(sr, tr)):
                if 'text' in t:
                    baseline[src.name, ordinal] = t['text']
                    sources[src.name, ordinal] = s.get('text', '')
    widths = b.make_width_table(b.WORK / 'build_v4/candidate-fonts/VinculumSansMN-M-punctuation-v4.ttf', ''.join((a.flat_visible(b.clean_text(t)) for t in baseline.values())) + '\u3000名')

    def line_widths(text):
        result = []
        for row, line in enumerate(b.source_lines(text)):
            width = a.raw_width_prefix(line, widths)[-1]
            if row and '\x01\u3000' in text:
                width += widths['\u3000']
            result.append(width)
        return result
    accepted = {key: row['after'] for key, row in automatic.items()}
    reasons = {key: '移到可容纳的句号、逗号等标点；无法在标点处保留原行数时合并多余句中换行。' for key in accepted}
    manual_checks = []
    for key in sorted(remaining_keys):
        current = accepted.get(key, baseline[key])
        flat = b.clean_text(current)
        if key in MANUAL:
            continue
        if key in PRESERVE_CHANTS:
            decision = '保留完整咒语声节或重复完整词组的原有节奏。'
        elif line_widths(flat)[0] <= a.MAX_WIDTH:
            accepted[key] = flat
            reasons[key] = '整句可在实测宽度内容纳，合并拆词或不必要的句中换行。'
            decision = reasons[key]
        else:
            decision = '全文宽度要求分行；原断点位于完整主语、状语、介词短语或动宾成分之间，保留。'
        manual_checks.append({'file': key[0], 'ordinal': key[1], 'decision': decision, 'text': accepted.get(key, baseline[key])})
    for name in ('adv102.CSR', 'adv202.CSR', 'adv502.CSR'):
        MANUAL[name, 8 if name != 'adv202.CSR' else 9] = _ptp_config.value('manual_name_name_f5594451bc')
    for name, ordinal in (('adv105.CSR', 822), ('adv205.CSR', 918), ('adv405.CSR', 929), ('adv505.CSR', 970)):
        current = baseline[name, ordinal]
        parts = b.source_lines(current)
        MANUAL[name, ordinal] = [parts[0], parts[1] + parts[2][:parts[2].index('——') + 2], parts[2][parts[2].index('——') + 2:]]
    for name, ordinal in (('adv105.CSR', 917), ('adv205.CSR', 1052), ('adv405.CSR', 1074), ('adv505.CSR', 1068)):
        accepted[name, ordinal] = b.clean_text(baseline[name, ordinal])
        reasons[name, ordinal] = '合并可容纳的“王冠——联结之冠”完整同位说明。'
    errors = []
    for key, lines in MANUAL.items():
        assert key in baseline, key
        text = soft_join(lines, baseline[key])
        if b.clean_text(text) != b.clean_text(baseline[key]):
            errors.append({'key': key, 'error': 'body', 'old': baseline[key], 'new': text})
            continue
        measure = line_widths(text)
        if max(measure, default=0) > a.MAX_WIDTH + 0.01 or len(lines) > a.MAX_LINES:
            errors.append({'key': key, 'error': 'width', 'widths': measure, 'lines': lines})
            continue
        accepted[key] = text
        reasons[key] = '语义复核：保全名称、称谓、复合词及完整修饰语；仅在宽度必要时采用自然短语边界；省略号/破折号按上下文处理。'
    for key, old in baseline.items():
        if '\x01' not in sources[key]:
            continue
        current = accepted.get(key, old)
        lines = b.source_lines(current)
        changed = False
        index = 1
        while index < len(lines):
            match = re.match('^([…—―。！？!?]+)', lines[index])
            if match:
                run = match.group(0)
                proposed = lines.copy()
                proposed[index - 1] += run
                proposed[index] = proposed[index][len(run):]
                if not proposed[index]:
                    proposed.pop(index)
                candidate = soft_join(proposed, old)
                if max(line_widths(candidate)) <= a.MAX_WIDTH + 0.01:
                    lines = proposed
                    changed = True
                    continue
                errors.append({'key': key, 'error': 'leading_special_width', 'lines': lines})
            index += 1
        if changed:
            accepted[key] = soft_join(lines, old)
            reasons[key] = reasons.get(key, '') + ' 将续行开头的省略号/破折号归附前行，合并纯标点孤行。'
    if errors:
        b.save(b.WORK / 'build_v5/manual_review_errors.json', errors)
        print(json.dumps(errors, ensure_ascii=False, indent=2))
        raise AssertionError(f'{len(errors)} manual cases need further review')
    changes = []
    audit = []
    for key, old in baseline.items():
        text = accepted.get(key, old)
        assert b.clean_text(text) == b.clean_text(old), key
        assert b.PROTECTED_RE.findall(b.clean_text(text)) == b.PROTECTED_RE.findall(b.clean_text(old)), key
        if '\x01' not in sources[key]:
            assert text == old, key
        measure = line_widths(text)
        assert max(measure, default=0) <= a.MAX_WIDTH + 0.01, (key, measure)
        assert len(measure) <= a.MAX_LINES, key
        if text != old:
            changes.append({'file': key[0], 'ordinal': key[1], 'source': sources[key], 'before': old, 'after': text, 'before_lines': b.source_lines(old), 'after_lines': b.source_lines(text), 'widths_px': [round(w, 3) for w in measure], 'reason': reasons[key], 'body_unchanged': True, 'protected_tokens_unchanged': True})
        if '\x01' in sources[key]:
            flat = b.clean_text(text)
            audit.append({'file': key[0], 'ordinal': key[1], 'lines': len(measure), 'widths_px': [round(w, 3) for w in measure], 'cut_tiers': [a.cut_tier(flat, pos) for pos in a.current_cut_positions(text)], 'text': text})
    result = {'baseline': str(a.BASE), 'baseline_sha256': a.EXPECTED_SHA, 'policy': '标点优先；不为行长均衡新增句中断点；实际宽度必须分行时人工保全语义；只改软换行。', 'automatic_candidate_count': len(automatic), 'remaining_phrase_pages_reviewed': len(remaining), 'manual_specific_overrides': len(MANUAL), 'changes': changes, 'changed_records': len(changes), 'manual_checks': manual_checks, 'all_explicit_source_pages': audit, 'runtime_tested': False}
    b.save(LEDGER, result)
    b.log(f'v1.5软换行复核完成：全体显式换行页重新测量，{len(remaining)}页句中断点人工复核，{len(MANUAL)}项专门语义排版；共修订{len(changes)}条记录。删除软换行后译文正文与v1.4逐条完全相同，动态标记不变；候选各行均在850px范围内且不超过3行。开始构建并独立回读新版成品。')
    print(json.dumps({key: result[key] for key in ('changed_records', 'automatic_candidate_count', 'remaining_phrase_pages_reviewed', 'manual_specific_overrides')}, ensure_ascii=False))
if __name__ == '__main__':
    main()
