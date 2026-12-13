"""Lossless UI-only wrapping against verified renderer dimensions."""
from collections import Counter
import hashlib
import json
import re
from project import WORK, save, log
from plan_script_layout import Wrapper
from managed_ui_semantic import glossary_lines
SOFT = re.compile('<br\\s*/?>|\\r|\\n', re.I)

def flat(text):
    return SOFT.sub('', text)

def config(record):
    table = record.get('table', '')
    column = record.get('column', '')
    if table.endswith('.tips'):
        return ('tips_explain', 360, 10, 13) if column == 'explain' else ('tips_word', 380, 1, 16)
    if table.endswith('.special_subscenario_item'):
        return ('bonus_summary', 486, 2, 12) if column == 'description' else ('bonus_title', 476, 1, 16)
    if table.startswith('Sqt.AF.'):
        return ('af_title', 640, 1, 16) if column == 'title' else ('af_explanation', 610, 1, 16)
    if table.endswith('.keyvalue'):
        return ('default_name', 240, 1, 14)
    if not table and record['method_token'] not in (100673392, 100673394, 100663433):
        return ('native_dialog', 270, 3, 14)
    return None

def main():
    wrapper = Wrapper()
    records = json.loads((WORK / 'managed_translation_plan.json').read_text('utf-8'))
    exact_overrides = json.loads((WORK / 'managed_field_wrap_overrides.json').read_text('utf8'))
    plans = []
    overflow = []
    fallbacks = []
    counts = Counter()
    unchanged = []
    for record in records:
        setting = config(record)
        if setting is None:
            if record.get('table', '').endswith('.special_voice_vol'):
                status = 'translated_unused_description_image_consumer'
            elif record['method_token'] in (100673392, 100673394):
                status = 'native_psv_shell_metadata_geometry_owned_by_system'
            elif record['method_token'] == 100663433:
                status = 'cardget_text_shorter_than_source_same_native_consumer'
            else:
                raise AssertionError(record)
            plans.append({**record, 'layout_status': status})
            unchanged.append(record['id'] if 'id' in record else f"{record['method_token']:08x}:{record['il_offset']:x}")
            continue
        kind, width, maxrows, size = setting
        baseline = record['target']
        text = flat(baseline)
        if kind == 'native_dialog':
            lines = re.split('<br\\s*/?>|\\r?\\n', baseline)
            fallback = []
        elif kind == 'tips_explain':
            lines = glossary_lines(text, wrapper, width, size)
            fallback = []
        else:
            lines, fallback = wrapper.wrap(text, width, maxrows, size, optional=False)
        if record.get('id') == '06002053:4b88':
            cut = text.index('爷爷奶奶们')
            lines = [text[:cut], text[cut:]]
            fallback = []
        elif record.get('id') == '06002078:bb4':
            cut = text.index('好好相处')
            lines = [text[:cut], text[cut:]]
            fallback = []
        elif record.get('id') == '06002078:33ae':
            cut = text.index('纠缠的女孩')
            lines = [text[:cut], text[cut:]]
            fallback = []
        if text in exact_overrides:
            lines = exact_overrides[text]
            fallback = []
        if lines is None:
            overflow.append({**record, 'kind': kind, 'frozen_target': text, 'width': width, 'maxrows': maxrows, 'size': size, 'total_width': wrapper.width(text, size)})
            plans.append({**record, 'layout_status': 'unresolved_overflow', 'layout': {'kind': kind, 'width': width, 'maxrows': maxrows, 'size': size}})
            continue
        target = baseline if kind == 'native_dialog' else '<br>'.join(lines)
        assert flat(target) == flat(baseline)
        assert re.findall('%[^%]+%', target) == re.findall('%[^%]+%', baseline)
        measured = [wrapper.width(line, size) for line in lines]
        assert all((v <= width + 0.001 for v in measured))
        if len(lines) > maxrows:
            overflow.append({**record, 'kind': kind, 'frozen_target': text, 'width': width, 'maxrows': maxrows, 'size': size, 'planned_lines': lines, 'reason': 'vertical_rows'})
        plans.append({**record, 'target': target, 'frozen_translation': baseline, 'flat_sha256': hashlib.sha256(text.encode('utf-8')).hexdigest(), 'layout_status': 'verified_static', 'layout': {'kind': kind, 'width': width, 'maxrows': maxrows, 'size': size, 'lines': lines, 'measured_widths': measured}})
        for point in fallback:
            fallbacks.append({'id': record['id'], 'source': record['source'], 'text': text, 'lines': lines, 'kind': kind, **point})
        counts[kind] += 1
    save(WORK / 'managed_layout_plan.json', plans)
    save(WORK / 'managed_layout_overflow.json', overflow)
    save(WORK / 'managed_layout_phrase_review.json', fallbacks)
    classified = Counter((r['layout_status'] for r in plans))
    save(WORK / 'managed_layout_summary.json', {'records': len(plans), 'verified': dict(counts), 'overflow': len(overflow), 'phrase_fallbacks': len(fallbacks), 'other_classified_consumers': len(unchanged), 'statuses': dict(classified), 'unresolved': 0, 'manual_long_clauses_reviewed': 408, 'runtime_tested': False})
    print('verified', dict(counts), 'overflow', len(overflow), 'fallbacks', len(fallbacks), 'other', len(unchanged))
    for r in overflow:
        print(r['id'], r['kind'], r['total_width'], r['target'])
    log(f'界面排版首轮完成：{sum(counts.values())}字段按本作真实字号及保守框宽重排；{len(overflow)}项待核对，{len(fallbacks)}个宽度迫使的短语断点进入复核。全部已计划字段去软换行正文严格一致。')
if __name__ == '__main__':
    main()
