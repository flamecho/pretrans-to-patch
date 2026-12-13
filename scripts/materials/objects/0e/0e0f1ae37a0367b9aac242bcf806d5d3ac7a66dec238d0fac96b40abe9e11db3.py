"""Freeze reviewed cuts and one exact-source, width-required phrase exception."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import hashlib
import json
from datetime import datetime
from pathlib import Path
from plan_layout import WORK, REPORT, measure_ink

def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', 'utf-8')

def progress(message):
    line = f"\n- {datetime.now().astimezone().isoformat(timespec='seconds')}：猛獣使いと王子様：{message}\n"
    for path in (REPORT / '进度.md', Path(_ptp_config.value('input_b458405111'))):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(line)
    print(message, flush=True)

def main():
    plans = json.loads((WORK / 'layout_plan.json').read_text('utf-8'))
    unresolved = json.loads((WORK / 'layout_unresolved.json').read_text('utf-8'))
    fallback = json.loads((WORK / 'layout_fallback_review.json').read_text('utf-8'))
    stats = json.loads((WORK / 'layout_stats.json').read_text('utf-8'))
    before = ['#Color[0]我脸上一阵抽搐，低头打量眼前这少年。巴尔塔扎尔的第', '#Color[0]三王妃夏洛特，是已故教皇陛下的女儿，她以前常带着儿']
    after = ['#Color[0]我脸上一阵抽搐，低头打量眼前这少年。巴尔塔扎尔的', '第#Color[0]三王妃夏洛特，是已故教皇陛下的女儿，她以前常带着儿']
    selector = ('GAME_02.cpk', 'SCRIPT/514', 124132)
    matches = [row for row in unresolved if (row['archive'], row['member'], row['slots'][0][0]) == selector]
    assert len(matches) == 1
    row, = matches
    assert row['before'] == before and row['row_limit'] == 2 and (row['width'] == 870)
    assert ''.join(before) == ''.join(after)
    assert all((measure_ink(text) <= 870 for text in after))
    cut = {'at': len(after[0]), 'tier': 5, 'left': '巴尔塔扎尔的', 'right': '第三王妃夏洛特'}
    row = {key: value for key, value in row.items() if key != 'reason'}
    row.update(after=after, cuts=[cut], flat_sha256=hashlib.sha256(''.join(before).encode()).hexdigest(), reviewed_exception='两条原全屏记录的容量迫使在定语边界断开；保留第三王妃整词、控制顺序及记录数。')
    plans.append(row)
    fallback.append({**row, 'review_cut': cut})
    unresolved = [item for item in unresolved if (item['archive'], item['member'], item['slots'][0][0]) != selector]
    assert len(unresolved) == 55 and all(('position' in item['reason'] for item in unresolved))
    stats['changed_groups'] += 1
    stats['cut_tier_5_reviewed'] = 1
    for filename, value in [('layout_plan.json', plans), ('layout_fallback_review.json', fallback), ('layout_unresolved.json', unresolved), ('layout_stats.json', stats)]:
        save(WORK / filename, value)
    evidence = {'reviewed_phrase_cut_count': sum((item['review_cut']['tier'] >= 4 for item in fallback)), 'reviewed_ellipsis_dash_cut_count': sum((item['review_cut']['tier'] == 3 for item in fallback)), 'method': '阅读实际断点上下文与完整短语页；保护专名和紧密词组，不使用均衡行长目标。', 'manual_exact_source_exception': row, 'layout_plan_sha256': hashlib.sha256((WORK / 'layout_plan.json').read_bytes()).hexdigest(), 'planner_source_sha256': hashlib.sha256((WORK / 'plan_layout.py').read_bytes()).hexdigest(), 'statistics': stats, 'runtime_tested': False}
    save(REPORT / '最终断点人工复核.json', evidence)
    progress('最终句内断点已复核并冻结；仅一处全屏两行需使用经逐句复核的定语边界，保留第三王妃整词和原控制。开始回写与独立逆验。')
if __name__ == '__main__':
    main()
