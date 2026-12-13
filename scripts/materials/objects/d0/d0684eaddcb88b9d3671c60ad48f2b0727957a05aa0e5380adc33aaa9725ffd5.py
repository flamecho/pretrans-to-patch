"""Model-authored UI additions, kept separate from supplied DB wording."""
import _ptp_source_config_a1a52ea8d4 as _ptp_config
from collections import Counter
import json
from pathlib import Path
import re
import unicodedata
WORK = Path(__file__).resolve().parent
NAMES = _ptp_config.value('names_6827bf959e')
DIRECT = _ptp_config.value('direct_b5be9a6726')
SPECIALS = _ptp_config.value('specials_fba2dc135b')

def model_translation(record):
    source = record['source']
    if record['offset'] in DIRECT:
        return (DIRECT[record['offset']], 'model_direct_contextual_translation')
    if source in SPECIALS:
        return (SPECIALS[source], 'model_direct_extra_label')
    for prefix, chinese in [('壁紙：', '壁纸：'), ('原画：', '原画：'), ('設定画：使い魔', '设定图：使魔'), ('クリア特典ボイス：', '通关特典语音：')]:
        if source.startswith(prefix):
            return (chinese + NAMES[source[len(prefix):]], 'model_direct_consistent_label')
    if source.startswith('カウントダウンボイス：'):
        suffix = unicodedata.normalize('NFKC', source.split('：', 1)[1])
        suffix = suffix.replace('1週間前', '一周前').replace(_ptp_config.value('original_text_2008195098'), _ptp_config.value('replacement_text_0613bb5a3b')).replace('日前', '天前')
        return ('倒计时语音：' + suffix, 'model_direct_countdown_label')
    if source.startswith('アイキャッチ：'):
        suffix = source.split('：', 1)[1]
        if suffix.endswith('ルート'):
            suffix = NAMES[suffix.removesuffix('ルート')] + '路线'
        else:
            suffix = unicodedata.normalize('NFKC', suffix)
        return ('过场：' + suffix, 'model_direct_interlude_label')
    if re.fullmatch('[０-９]+年度版(?:オープニング|エンディング)ムービー', source):
        year = unicodedata.normalize('NFKC', source[:4])
        part = '片头' if 'オープニング' in source else '片尾'
        return (year + '版' + part + '动画', 'model_direct_movie_label')
    if source.endswith('[スクロール画像]'):
        year = unicodedata.normalize('NFKC', source[:4])
        label = '包装插画' if 'パッケージ' in source else '宣传CG'
        return (year + '版' + label + '[滚动图片]', 'model_direct_gallery_label')
    if re.fullmatch('[０-９]+月[０-９]+日', source):
        return (unicodedata.normalize('NFKC', source), 'model_direct_date_label')
    return (None, None)

def main():
    path = WORK / 'native_translation_ledger.json'
    records = json.loads(path.read_text('utf-8'))
    missing = []
    counts = Counter()
    for record in records:
        if record['classification'].endswith(('excluded', 'preserved')):
            continue
        if 'translation' not in record:
            target, provenance = model_translation(record)
            if target is None:
                missing.append(record)
                continue
            record['translation'] = target
            record['provenance'] = provenance
        assert record['translation']
        assert record['translation'].count('\n') == record['source'].count('\n')
        for pattern in ['%(?:0?\\d+)?[ds]', '@']:
            assert re.findall(pattern, record['translation']) == re.findall(pattern, record['source']), record
        counts[record['provenance']] += 1
        record['wording_frozen'] = True
    path.write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('COUNTS', dict(counts), 'MISSING', len(missing))
    for record in missing:
        print(hex(record['offset']), repr(record['source']))
    assert not missing
if __name__ == '__main__':
    main()
