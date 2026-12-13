"""Independent audit of frozen wording, planned advances and risky soft cuts."""
import json
import re
from collections import Counter
from project import WORK, save, log
CLOSE = '，。！？；：、,.!?;:）】》」』〕〉”’％%'
OPEN = '（【《「『〔〈“‘'
DEPENDENT_LEFT = '不没未很太更最第把被给从向对在与及和而或但的地得'
DEPENDENT_RIGHT = '的地得着过了们'

def main():
    records = {r['id']: r for r in json.loads((WORK / 'script_translation_frozen.json').read_text('utf-8'))}
    plans = json.loads((WORK / 'script_layout_plan.json').read_text('utf-8'))
    overflow = json.loads((WORK / 'script_layout_overflow.json').read_text('utf-8'))
    advances = {int(k): value for k, value in json.loads((WORK / 'font_advance_map.json').read_text('utf-8')).items()}
    seen = set()
    risks = []
    issues = []
    counts = Counter()
    for plan in plans:
        record_id = plan['record']
        assert record_id not in seen, record_id
        seen.add(record_id)
        record = records[record_id]
        lines = plan['lines']
        if ''.join(lines) != record['target']:
            issues.append({'record': record_id, 'issue': 'wording_changed'})
        if len(lines) > plan['maxrows']:
            issues.append({'record': record_id, 'issue': 'row_limit'})
        offset = 0
        for index, line in enumerate(lines):
            expanded = line.replace('%name%', '千' * 5)
            missing = {c for c in expanded if c not in '\r\n' and ord(c) not in advances}
            if missing:
                issues.append({'record': record_id, 'issue': 'missing_advance', 'characters': ''.join(sorted(missing))})
            width = sum((advances.get(ord(c), 24) for c in expanded if c not in '\r\n')) * plan['size'] * 16 / 220
            if width > plan['width'] + 0.001:
                issues.append({'record': record_id, 'issue': 'width', 'line': line, 'width': width})
            if expanded and expanded[0] in CLOSE and index:
                risks.append({'record': record_id, 'issue': 'leading_closing', 'line': line, 'lines': lines})
            if expanded and expanded[-1] in OPEN and (index < len(lines) - 1):
                risks.append({'record': record_id, 'issue': 'trailing_opening', 'line': line, 'lines': lines})
            if index < len(lines) - 1:
                offset += len(line)
                for token in re.finditer('%name%', record['target']):
                    if token.start() < offset < token.end():
                        issues.append({'record': record_id, 'issue': 'macro_cut', 'offset': offset})
                previous, following = (line[-1:], lines[index + 1][:1])
                if previous not in '，。！？；：、,.!?;:）】》」』〕〉”’…—―─':
                    counts['phrase_cut'] += 1
                    if previous in DEPENDENT_LEFT or following in DEPENDENT_RIGHT:
                        risks.append({'record': record_id, 'issue': 'dependent_phrase_cut', 'left': line, 'right': lines[index + 1], 'lines': lines})
                else:
                    counts['punctuation_cut'] += 1
                if previous in '…—―─' or following in '…—―─':
                    risks.append({'record': record_id, 'issue': 'special_pause', 'left': line, 'right': lines[index + 1], 'lines': lines})
            visible_length = len(line.replace('%name%', '千寻').strip())
            if len(lines) > 1 and visible_length <= 4:
                risks.append({'record': record_id, 'issue': 'short_row', 'index': index, 'line': line, 'lines': lines})
        counts['planned'] += 1
    expected = {i for i, r in records.items() if r['role'] == 'body'}
    assert seen | {q['record'] for q in overflow} == expected
    assert not seen & {q['record'] for q in overflow}
    save(WORK / 'body_layout_independent_risks.json', risks)
    summary = {'planned': len(plans), 'overflow': len(overflow), 'expected_body': len(expected), 'issues': issues, 'risk_counts': dict(Counter((r['issue'] for r in risks))), 'cuts': dict(counts), 'soft_wording_preservation': not any((q['issue'] == 'wording_changed' for q in issues)), 'runtime_tested': False, 'limitation': 'Per-record independent metric audit. Real pb page accumulation across wait and structural blank lines must also be checked by builder.'}
    save(WORK / 'body_layout_independent_audit.json', summary)
    log(f'独立回读软换行计划{len(plans)}条：冻结正文/姓名宏/字宽/单段行数检查发现{len(issues)}项硬错误，短行/特殊停顿/短语风险共{len(risks)}项进入人工筛查；真实wait累计页高仍由主构建验证。')
    print(json.dumps({k: v for k, v in summary.items() if k != 'issues'}, ensure_ascii=False))
if __name__ == '__main__':
    main()
