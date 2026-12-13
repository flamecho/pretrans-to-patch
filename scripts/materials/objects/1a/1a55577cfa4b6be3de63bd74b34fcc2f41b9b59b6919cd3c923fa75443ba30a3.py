"""Reviewed display-only nameplates, phone headers, and pronunciation annotations."""
import _ptp_source_config_c2377310ae as _ptp_config
import re
from project import *
NAME_MAP = _ptp_config.value('name_map_e6ad401113')
SUBJECT_PAIRS = _ptp_config.value('text_data_68d789c9db')
SUBJECTS = dict((line.split('|', 1) for line in SUBJECT_PAIRS.splitlines()))
FROM = _ptp_config.value('from_5be9ff9032')
RUBY = dict(zip(['ナイト', 'すべ', 'セント', 'あかがね', 'しらかめ', 'かみくら', 'そうおう', 'やましろ', 'みかど', 'きんりゅうじ', 'ほくおうぎじゅく', 'しゅんじゅん', 'めと', 'どうきん', 'しょ', 'ラブロワイヤル', 'リズム', 'そ', 'すすむ', 'ふうらいじんもん', 'バトルロワイヤル', 'ダークナイト・スコア', 'デラックス', 'すす', 'きら', 'ごうしゃ'], ['骑士', '术', '圣', '赤金', '白龟', '神藏', '苍樱', '山城', '御门', '金龙寺', '北奥义塾', '逡巡', '娶', '同衾', '背负', '恋爱大混战', '节奏', '扫兴', '奖梦', '风雷神门', '大混战', '暗夜乐谱', '豪华', '冲洗', '闪耀', '豪奢']))
PLACE = _ptp_config.value('place_c65446a6a0')

def speaker(source):
    if source in NAME_MAP:
        return NAME_MAP[source]
    if re.fullmatch('[１-９1-9ＡＢAB？。＆&・]+', source):
        return source
    for separator in ('・', '＆', '&'):
        if separator in source:
            return separator.join((speaker(part) for part in source.split(separator)))
    for key in sorted(NAME_MAP, key=len, reverse=True):
        if source.startswith(key):
            tail = source[len(key):]
            if re.fullmatch('[１-９1-9ＡＢAB？。]*', tail):
                return NAME_MAP[key] + tail
    raise ValueError(source)

def main():
    rec = json.loads((WORK / 'visible_script_records.json').read_text('utf8')) + json.loads((WORK / 'extra_visible_records.json').read_text('utf8'))
    out = []
    seen = set()
    errors = []
    for r in rec:
        key = (r['role'], r['source'])
        if key in seen:
            continue
        seen.add(key)
        if r['role'] == 'speaker':
            try:
                target = speaker(r['source'])
            except ValueError:
                errors.append(r['source'])
                continue
        elif r['role'] == 'mobilephone@title' and r['source'] in SUBJECTS:
            target = SUBJECTS[r['source']]
        elif r['role'] == 'mobilephone@from' and r['source'] in FROM:
            target = FROM[r['source']]
        elif r['role'] == 'ruby@value':
            target = RUBY[r['source']]
        elif r['role'] == 'place@name' and r['source'] in PLACE:
            target = PLACE[r['source']]
        else:
            continue
        out.append({'role': r['role'], 'source': r['source'], 'target': target, 'provenance': 'current_model_direct_context_review', 'reason': 'Visible field only; internal aliases and resource keys untouched.'})
    save(WORK / 'primary_field_supplements.json', out)
    print('entries', len(out), 'unresolved', errors)
    assert not errors
    log(f'名札/邮件头/地点及注音显示字段已逐项处理{len(out)}种；动态姓名%name%作为原子保留，资源键不变。继续补齐正文与辞典，并重新审核内联标签对应位置。')
if __name__ == '__main__':
    main()
