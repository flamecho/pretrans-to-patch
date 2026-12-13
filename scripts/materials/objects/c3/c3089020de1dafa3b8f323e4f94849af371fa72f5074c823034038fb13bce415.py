# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Lovelydoll/Wildmachine ver1.6: typed narrative, choices and character data."""
from pathlib import Path
from collections import Counter, defaultdict
import argparse, hashlib, json
from _lib.sgb import Archive, parse_archive
PACK_SHA256 = '67269336e0c357a2156617446acff406ef9f043c39916503b9537242bd6ff5d0'
DEFAULT_NAME = 'シルフィ'
SYSTEM_EVENTS = {'ヘルプ', '強化チュートリアル', '強化モード監視', 'パワー強化', 'スピード強化', 'テクニック協強化', 'ワープゾーン', '風の通り道', '風の通り道_2', '風の通り道：ショップエリア', '風の通り道：居住エリア', '風の通り道：高台', '風の通り道：ショップエリア_2', '風の通り道：風舟乗り場', 'ピュラス/舟乗り場ワープ', '入室の処理', 'アウトナビ', 'マップに戻る', 'チャージの処理', 'スキルの処理', 'バトルの処理', 'high&low', 'カード捲りの処理', '勝敗の処理', 'エンドロール', 'バトルチュートリアル', '探索チュートリアル', '差し入れチュートリアル', '狩り場へいく処理'}
SYSTEM_CHOICE_EVENTS = {'カフェ店員', 'パン屋', '果物屋', '魚屋', '野菜屋', 'コーヒー屋', 'オーナー', 'カードゲーム', 'レース開始', '受付係', 'ゴール時の処理'}
SYSTEM_CHOICE_SHEETS = {'日常会話', '基本会話', 'キャラクターデータ'}
SYSTEM_MESSAGE_COMMANDS = {('3b824e06-6aef-4f8d-a91b-cb12964439b1', 29)}
SYSTEM_CHOICE_COMMANDS = {('3b824e06-6aef-4f8d-a91b-cb12964439b1', 31), ('e1da3870-bf15-42d5-b64d-cc728aeb40fa', 2), ('e1da3870-bf15-42d5-b64d-cc728aeb40fa', 44)}
SHOP_EVENTS = {'カフェ店員', 'パン屋', '果物屋', '魚屋', '野菜屋', 'コーヒー屋', 'オーナー'}
TUTORIAL_TELOP_OWNERS = {('シュララ', '空き家に来た'), ('シュララ', '日常開始'), ('ノルディック', '行動開始イベント'), ('ダヴィ', 'ダヴィ０A'), ('エルマ', '１回目'), ('フクロウ', '金眼の竜との邂逅'), ('ラキ', 'イベント'), ('フェイ_2', 'イベントシート')}
SYSTEM_TELOP_COMMANDS = {('ba412ab3-6f83-41d6-a77e-ec77ac16d89d', 107), ('ba412ab3-6f83-41d6-a77e-ec77ac16d89d', 108), ('ba412ab3-6f83-41d6-a77e-ec77ac16d89d', 109), ('e5168650-cc34-40ee-8301-13059642a240', 170), ('f3eeaa37-5c40-47d6-b603-41aa008bcbb1', 105), ('4f93dc44-6af6-4713-8dbf-6901761dc670', 25), ('4f93dc44-6af6-4713-8dbf-6901761dc670', 29), ('983feb92-14fa-412c-81ee-241187cde729', 32), ('983feb92-14fa-412c-81ee-241187cde729', 36), ('9748381c-f9ec-42d4-ad2a-074955a93584', 32), ('9748381c-f9ec-42d4-ad2a-074955a93584', 36), ('7a795872-1da6-4486-a1bb-db313a84fa59', 91), ('983feb92-14fa-412c-81ee-241187cde729', 87)}

def display_lines(text, identity):
    text = text.replace('\\h[000]', DEFAULT_NAME).replace('\r\n', '\n')
    if '\\' in text or '\r' in text:
        raise ValueError(f'Unresolved macro/control {identity}: {text!r}')
    return text.split('\n')

def extract(data):
    owners = defaultdict(list)
    for e in data['events']:
        for sh in e['sheets']:
            owners[sh['script']].append((e['name'], sh['name']))
    rows, sources, exclusions = ([], [], [])
    counts = Counter()
    pending = []
    for s in data['scripts']:
        own = owners[s['guid']]
        for c in s['commands']:
            op, attrs = (c['op'], c['attrs'])
            if op not in (29, 30, 43, 44):
                continue
            key = (s['guid'], c['index'])
            src = {'file': s['file'], 'script': s['guid'], 'command': c['index'], 'owners': own}
            kind = {29: 'message', 30: 'choice', 43: 'dialogue', 44: 'telop'}[op]
            counts['total_' + kind] += 1
            reason = None
            if s['file'] == 'map/Map_000.sgr':
                reason = 'start/name/save/recovery UI'
            elif any((e in SYSTEM_EVENTS for e, sh in own)):
                reason = 'settings/tutorial/navigation/gameplay UI'
            elif any((sh == 'プロローグ途中セーブ' for e, sh in own)):
                reason = 'save UI'
            elif any((e == 'ピュララ' and sh in ('強化開始', 'レベルMAX') or (e == '強化モード' and sh == '強化MAX') for e, sh in own)):
                reason = 'machine enhancement UI'
            elif s['file'] == 'map/Map_009.sgr':
                if op == 44 and any((sh == 'キャラクターデータ' for e, sh in own)):
                    if s['guid'] in {'4c892038-d765-4080-8ffa-22826de503e9', '3d54d1eb-cb16-449a-bdac-1e9a7cbda235', '8f9921db-500f-42ea-a788-7af7719600c3', '648d0b53-f297-43a9-941a-f2d9e0cf242e', '8e0cec72-d9a1-4acc-81eb-ba4f7b16972c', '495fc830-aa13-41a8-a531-370ea1eca319'}:
                        reason = 'locked profile UI'
                else:
                    reason = 'gallery/trophy/music/model/unlock UI'
            if reason is None and op == 30:
                if any((e in SYSTEM_CHOICE_EVENTS or sh in SYSTEM_CHOICE_SHEETS for e, sh in own)):
                    reason = 'shop/gift/race menu'
                elif s['file'] in ('map/Map_007.sgr', 'map/Map_014.sgr', 'map/Map_016.sgr') and any((e == '出口' for e, sh in own)):
                    reason = 'navigation/cancel UI'
                elif key in SYSTEM_CHOICE_COMMANDS:
                    reason = 'tutorial/rest menu'
            if reason is None and op == 29 and (key in SYSTEM_MESSAGE_COMMANDS):
                reason = 'tutorial UI'
            if reason is None and op == 44:
                if any((sh == 'BATTLE発生' or e == 'ゴールの処理' or e in SHOP_EVENTS for e, sh in own)):
                    reason = 'battle/race/shop result UI'
                elif any((o in TUTORIAL_TELOP_OWNERS for o in own)):
                    reason = 'tutorial/unlock instructions'
                elif any((e == 'カードゲーム' for e, sh in own)):
                    reason = 'card game result UI'
                elif key in SYSTEM_TELOP_COMMANDS:
                    reason = 'tutorial/unlock/battle results'
                elif s['file'] == 'map/Map_008.sgr':
                    reason = 'race controls tutorial'
                elif s['file'] == 'map/Map_007.sgr' and any((e == '出口' for e, sh in own)):
                    reason = 'race cancellation UI'
                elif any((sh.startswith('お泊り') for e, sh in own)):
                    reason = 'gallery unlock UI'
                elif any((sh.startswith('エピローグ') for e, sh in own)):
                    reason = 'postgame continuation UI'
            if op == 30:
                n = attrs[0]['v']
                choices = attrs[1:n + 1]
                assert len(choices) == n and all((a['t'] == 3 for a in choices))
                counts['total_choice_items'] += n
                if reason:
                    counts['system_choice_items'] += n
                else:
                    counts['story_choice_items'] += n
                    for i, a in enumerate(choices):
                        text = ''.join(display_lines(a['v'], key))
                        assert text.strip()
                        rows.append(text)
                        sources.append(dict(src, kind=kind, choice=i))
            else:
                assert attrs[0]['t'] == 3
                text = attrs[0]['v']
                if key == ('6c25db5d-591f-401f-978f-5c83592c0b45', 2):
                    footer = '＜現在の所持金：\\Variable[50]G＞'
                    assert text.endswith(footer)
                    text = text[:-len(footer)]
                    counts['excluded_inline_money_status'] += 1
                if not text.strip():
                    reason = 'empty'
                if reason is None:
                    counts['hero_macros'] += text.count('\\h[000]')
                    lines = display_lines(text, key)
                    if op == 44:
                        rows.append(''.join(lines))
                        sources.append(dict(src, kind=kind))
                        counts['telop_rows'] += 1
                    else:
                        for start in range(0, len(lines), 3):
                            value = ''.join(lines[start:start + 3])
                            if value.strip():
                                rows.append(value)
                                sources.append(dict(src, kind=kind, page=start // 3))
                                counts[kind + '_pages'] += 1
            counts[('empty_' if reason == 'empty' else 'system_' if reason else 'narrative_') + kind] += 1
            if reason:
                exclusions.append(dict(src, kind=kind, reason=reason))
    counts['rows'] = len(rows)
    assert len(rows) == counts['message_pages'] + counts['dialogue_pages'] + counts['story_choice_items'] + counts['telop_rows']
    return (rows, sources, exclusions, dict(counts), pending)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('pack', type=Path)
    p.add_argument('out', type=Path)
    p.add_argument('--summary', type=Path)
    p.add_argument('--sources', type=Path)
    args = p.parse_args()
    if hashlib.sha256(args.pack.read_bytes()).hexdigest() != PACK_SHA256:
        raise ValueError('Unverified build')
    archive = Archive(args.pack)
    data = parse_archive(archive, event_direction=False, resource_versions=(7, 8, 9))
    assert len(data['scripts']) == 2093 and sum(data['command_counts'].values()) == 26877
    assert len(data['events']) == 1040 and len(data['files']) == 37
    assert len(data['heroes']) == 1 and data['heroes'][0]['name'] == DEFAULT_NAME
    rows, sources, excluded, counts, pending = extract(data)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(rows) + '\n')
    summary = {'pack_sha256': PACK_SHA256, 'name': DEFAULT_NAME, 'layout': 'single', 'members': len(archive.zip.infolist()), 'sgr': len(data['files']), 'maps': len(data['maps']), 'events': len(data['events']), 'scripts': len(data['scripts']), 'commands': sum(data['command_counts'].values()), 'counts': counts, 'pending': pending}
    for path, value in ((args.summary, summary), (args.sources, {'rows': sources, 'excluded': excluded})):
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps(summary, ensure_ascii=False))
if __name__ == '__main__':
    main()
