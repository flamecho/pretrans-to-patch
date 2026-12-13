import _ptp_source_config_b76081052e as _ptp_config
from collections import Counter
from pathlib import Path
import json
import re
import sys
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_10962f43f7'))
sys.path.insert(0, str(WORK))
from native_probe import progress

def main():
    rows = json.loads((REPORT / 'translation-intake.json').read_text(encoding='utf-8'))
    shared = {int(a): b.replace('\\n', '\n') for a, b in (l.split('\t', 1) for l in (WORK / 'shared_translations.tsv').read_text(encoding='utf-8').splitlines())}
    assert set(shared) == set(range(214))
    shared[0] = '『莉莉』'
    tests = _ptp_config.value('tests_31c723fcbd')
    unresolved = []
    corrections = _ptp_config.value('corrections_7c1ec10997')
    corrections.update({k + 9429: v for k, v in list(corrections.items())})
    for row in rows:
        if row['kind'] == 'nameplate':
            row['target_frozen'] = shared[row['index']]
            row['provenance'] = 'Direct translation by current assistant; native control-only and proper-title fields retained where applicable.'
            assert re.findall('@(?:#[0-9a-f]{6}|\\d{2}|[A-Z]{2})|%[sd]', row['source']) == re.findall('@(?:#[0-9a-f]{6}|\\d{2}|[A-Z]{2})|%[sd]', row['target_frozen']), row
        elif row['status'] in ('empty', 'developer_test'):
            row['target_frozen'] = tests.get(row['index'], row['source_flat'])
            row['provenance'] = 'Direct supplement of retained developer strings; no record removed.'
        else:
            target = row['target_candidate']
            assert target
            if row['index'] in corrections:
                row['review_correction'] = {'before': target, 'reason': 'Source distinguishes grandfather from his grandfather/ancestor; donor wrongly conflated them with great-grandfather.'}
                target = corrections[row['index']]
            count = row['source_flat'].count('『リリー』')
            if count:
                if target.count('莉莉') != count:
                    unresolved.append(row['index'])
                target = target.replace('莉莉', '『莉莉』')
            row['target_frozen'] = target
            row['provenance'] = 'Supplied SQLite artificialtrans.machineTrans.rengong; archive declares unproofread machine translation. Native name templates restored after consumer tracing.'
            assert target.count('『莉莉』') == count
            assert '\n' not in target and '\r' not in target
    assert not unresolved, unresolved
    (REPORT / 'translation-frozen.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
    char_set = set(''.join((x['target_frozen'] for x in rows)))
    elf = (WORK / 'original/EBOOT.elf').read_bytes()[192:]
    char_set.update(elf[583154:583667].decode('cp932').replace('\x00', ''))
    char_set.update('春花月天地心夢愛物語，。…―「」')
    char_set.difference_update('\r\n\t\x00')
    (REPORT / 'final-repertoire.txt').write_text(''.join(sorted(char_set)), encoding='utf-8')
    counts = Counter((x['kind'] for x in rows))
    print('Frozen', counts, 'chars', len(char_set), 'fullwidth', sum((ord(c) > 127 for c in char_set)))
    print('Name templates', sum((x['target_frozen'].count('『莉莉』') for x in rows)))
    progress(f"冻结措辞：{counts['message']}个消息槽、214项公共文字；442段姓名模板逐处恢复，译文仍保留玩家改名替换。补译来源和译库机翻声明已逐条记录。")
if __name__ == '__main__':
    main()
