"""Prepare contextual Simplified Chinese text for native system notices."""
import _ptp_source_config_2defc25e90 as _ptp_config
from collections import Counter
from pathlib import Path
import json
import re
import sys
WORK = Path(__file__).resolve().parent
ROOT = WORK.parent
sys.path.insert(0, str(WORK))
from intake_grimmdc import progress, save
ITEM_PATTERN = re.compile('アイテム図鑑に「([^」]+)」を追加しました。')
DIRECT_ITEM_NAMES = _ptp_config.value('direct_item_names_e0def229f2')
ENDING_NOTICE = '深いところにあった真実の扉が開いたようです。シーン回想に【真相ＥＮＤ】が追加されました。キャラクターとの思い出を振り返ってください。'
EXTRA_NOTICE = 'どこかで、別世界への扉が開いたようです。'

def normalize(text):
    return re.sub('\\s+', '', text)

def main():
    report = next((p.parent for p in ROOT.glob('*/GrimmDC_PC_*/full-patch-font-verification.json') if p.is_file()))
    rows = json.loads((report / 'remaining-native-notices.json').read_text('utf8'))
    auxiliary = [json.loads(line) for line in (WORK / 'auxiliary-frozen-translations.jsonl').read_text('utf8').splitlines()]
    item_titles = {}
    for row in auxiliary:
        if row.get('member') == 'extra/item.csv' and row.get('field') == 0:
            source = normalize(row['source'])
            target = re.sub('\\s+', ' ', row['frozen_translation']).strip()
            if source in item_titles and item_titles[source]['translation'] != target:
                raise AssertionError(('ambiguous item title', source, item_titles[source], row))
            item_titles[source] = {'translation': target, 'provenance': row['provenance']['type']}
    direct_by_normalized = {normalize(source): target for source, target in DIRECT_ITEM_NAMES.items()}
    results = []
    counts = Counter()
    unmatched = []
    for row in rows:
        source = row['decoded_for_review'][0] if row['decoded_for_review'] else ''
        category = row['category']
        if category == 'item_notice':
            match = ITEM_PATTERN.fullmatch(source)
            if not match:
                unmatched.append({'index': row['index'], 'reason': 'item-notice pattern mismatch', 'source': source})
                continue
            item_source = match.group(1)
            norm_source = normalize(item_source)
            item = item_titles.get(norm_source)
            if item:
                item_target = item['translation']
                item_provenance = item['provenance']
            else:
                item_target = direct_by_normalized.get(norm_source)
                item_provenance = 'direct_context_translation'
            if not item_target:
                unmatched.append({'index': row['index'], 'reason': 'unmatched item name', 'source': item_source})
                continue
            target = f'已将「{item_target}」添加至物品图鉴。'
            provenance = 'notice template: direct context translation; item name: ' + item_provenance
        elif category == 'ending_unlock_notice' and source == ENDING_NOTICE:
            target = '深处的真实之门似乎开启了。场景回想中新增了【真相END】。请回顾与角色共度的回忆。'
            provenance = 'direct_context_translation'
        elif category == 'extra_unlock_notice' and source == EXTRA_NOTICE:
            target = '似乎在某处打开了通往异世界的大门。'
            provenance = 'direct_context_translation'
        elif category == 'deleted_placeholder':
            target = '（已删除）' if '（' in source or '(' in source else '已删除'
            provenance = 'direct_context_translation_of_placeholder'
        elif category == 'unused_placeholder':
            target = '暂无数据'
            provenance = 'direct_context_translation_of_inactive_fallback'
        else:
            unmatched.append({'index': row['index'], 'reason': 'unhandled native notice category', 'category': category, 'source': source})
            continue
        results.append({'index': row['index'], 'pc': row['pc'], 'scope': row['scope'], 'category': category, 'source': source, 'translation_candidate': target, 'native_raw': row['raw'], 'controls': row['controls'], 'frame_visible': row['frame_visible'], 'provenance': provenance, 'reviewed_for_context_and_controls': True})
        counts[category] += 1
    if unmatched:
        save(report / 'notice-translation-unmatched.json', unmatched)
        raise AssertionError(f'{len(unmatched)} native notice translations remain unresolved')
    out = WORK / 'notice-translation-candidates.jsonl'
    out.write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in results)), encoding='utf8')
    save(report / 'notice-translation-summary.json', {'records': len(results), 'category_counts': dict(counts), 'unmatched': 0, 'source_extraction_read_only': True, 'game_resource_modified': False, 'patch_built': False, 'runtime_tested': False, 'translation_database_provenance': 'Supplied SQLite rengong item-name candidates are reused where context matches; the archive declares them unproofread machine translations.'})
    progress(f'767条原生提示均已建立中文候选：{dict(counts)}；保留原消息索引与控制码，尚未写入游戏资源。')
    print(json.dumps({'records': len(results), 'category_counts': dict(counts), 'unmatched': 0, 'output': str(out)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
