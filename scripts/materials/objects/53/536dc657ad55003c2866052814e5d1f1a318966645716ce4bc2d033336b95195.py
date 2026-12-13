"""Title-specific transcription/translation and clean-before-type recipes."""
import _ptp_source_config_461353dc2a as _ptp_config
from collections import defaultdict
from pathlib import Path
import csv
import hashlib
import json
import re
import sqlite3
from revision_support import WORK, BASE, REPORT, save, progress
from extract_and_match import decode, normalized
from build_ui_resources import NAMES, NPC
FONT = 'chill-round-v3.200/ChillRoundFBold.otf'
STYLE = {'font': FONT, 'fill_expand': 0.125, 'raster_scale': 8}
CHARACTERS = _ptp_config.value('characters_f81d5821ef')

def label(source, target, box, size, fill='#570d13', stroke='#fff0dc', stroke_width=0.8, **extra):
    return dict(source=source, text=target, box=box, size=size, fill=fill, stroke=stroke, stroke_width=stroke_width, **STYLE, **extra)

def make_catalog():
    records = {}

    def add(path, labels, strategy='ink', **extras):
        assert path not in records, path
        assert (WORK / 'original_images' / path).exists(), path
        records[path] = dict(source=path, labels=labels, clean_strategy=strategy, **extras)

    def sys(name, labels, strategy='ink', **extras):
        add('image/sysimage/' + name + '.gim', labels, strategy, **extras)

    def states(source, target, boxes, size, colors=None, **extra):
        colors = colors or [('#570d13', '#fff0dc'), ('#570d13', '#ffd45b')]
        return [label(source, target, box, size, *colors[i], **extra) for i, box in enumerate(boxes)]
    relation = list(csv.reader(decode((BASE / 'native_extract/system_resources/system_resident/relatename_image.csv').read_bytes()).splitlines()))
    for row in relation[1:]:
        if len(row) < 2 or not row[0]:
            continue
        key, jp = row[:2]
        if key == 'name_o_hime':
            jp = '姫'
            target = '公主'
        else:
            target = {**NAMES, **NPC}[jp]
        family = key[:6]
        if family == 'name_o':
            box, fill, edge, sw = ([14, 8, 111, 29], '#55252e', '#fffefb', 0.8)
        else:
            box, fill, edge, sw = ([14, 7, 111, 28], '#250438', '#e6ffff', 0.9)
        size = 14
        if len(target) >= 5:
            size = 13
        if key == 'name_p_engei_head':
            box = [13, 7, 112, 28]
        add(f'subimage/name/{key}.gim', [label(jp, target, box, size, fill, edge, sw)], 'name_family', family=family)
    keys = []
    for p in sorted((WORK / 'original_images/image/memory').glob('[mt]_*.gim')):
        key = p.stem
        prefix, suffix = key.split('_', 1)
        stem = re.sub('(best|good|bad|black|white|kodomo|otona|bara_oyako|bara_brother|zoo|married|ace|julius)_end\\d?$', '', suffix).rstrip('_')
        numbered = re.fullmatch('([a-z]+)(\\d+)', suffix)
        source = target = None
        char_key = 'deedam' if suffix.startswith('tweedle') else next((k for k in CHARACTERS if suffix.startswith(k)), None)
        if numbered and (numbered[1] in CHARACTERS or numbered[1] == 'tweedle'):
            char_key = 'deedam' if numbered[1] == 'tweedle' else numbered[1]
            jp, ch = CHARACTERS[char_key]
            source, target = (jp + numbered[2], ch + numbered[2])
        elif char_key:
            jp, ch = CHARACTERS[char_key]
            endings = _ptp_config.value('endings_125f339253')
            for token, jpend, chend in endings:
                if token in suffix:
                    num = suffix[len(suffix.split(token)[0]) + len(token):]
                    if token in ('bara_oyako_end', 'bara_brother_end', 'zoo_end', 'married_end', 'ace_end', 'julius_end'):
                        source, target = (jpend, chend)
                    else:
                        source, target = (jp + '・' + jpend + num, ch + '·' + chend + num)
                    break
            if source is None:
                assert suffix.endswith('_end'), key
                source, target = (jp + 'END', ch + '结局')
        else:
            friend = re.fullmatch('(aka|bou|yuu|tou)_(aka|bou|yuu|tou)', suffix)
            if friend:
                jps = _ptp_config.value('jps_714361f3a5')
                chs = _ptp_config.value('chs_8aaa0c8be8')
                source = f'友情イベント・{jps[friend[1]]}（{jps[friend[2]]}）'
                target = f'友情·{chs[friend[1]]}（{chs[friend[2]]}）'
            else:
                extras = _ptp_config.value('extras_21f4f5f58c')
                source, target = extras[suffix]
        size = 10
        if len(target) > 10:
            size = 9
        add(f'image/memory/{key}.gim', [label(source, target, [2, 43, 107, 61], size, '#f7f1ed', '#480601', 0.8)], 'caption_ink')
        keys.append(key)
    title = _ptp_config.value('title_43cd20fd5f')
    for i, (jp, ch) in enumerate(title):
        sys(f'title_btn_{i}', states(jp, ch, [[16, 4, 83, 25], [16, 33, 83, 54]], 12), 'button_ink')
    option = _ptp_config.value('option_536a13d85c')
    for i, (jp, ch) in enumerate(option):
        sys(f'option_btn_{i}', states(jp, ch, [[24, 6, 108, 30], [24, 44, 108, 68]], 15 if len(ch) <= 4 else 11), 'button_ink')
    for key, jp, ch in [('gen', '原作バージョン', '原作篇'), ('par', '学園パロディ', '学园番外篇'), ('osu', 'お勧めモード診断', '推荐模式测试')]:
        sys('mode_' + key, states(jp, ch, [[42, 3, 222, 35], [42, 41, 222, 73]], 17, colors=[('#715243', '#c8b79d'), ('#573020', '#fff1ce')]), 'brown_ink')
    for key, ch in [('yes', '是'), ('no', '否')]:
        sys('dialog_btn_' + key, states('はい' if key == 'yes' else 'いいえ', ch, [[2, 0, 68, 24], [2, 26, 68, 50]], 18, colors=[('#353535', '#fffefa'), ('#ffb342', '#3d1c08')], stroke_width=1), 'transparent')
    for key, jp, ch in [('qsave', 'クイックセーブしますか？', '是否快速保存？'), ('qload', 'クイックロードしますか？', '是否读取快速存档？'), ('title', 'タイトルに戻りますか？', '是否返回标题？'), ('endmemory', '回想を中断しますか？', '是否结束回想？')]:
        sys('dialog_' + key, [label(jp, ch, [19, 20, 252, 48], 16, '#25202a', '#fffefa', 1)], 'dark_ink')
    prompts = _ptp_config.value('prompts_f39d970561')
    for key, (jp, ch) in prompts.items():
        lines = ch.split('\n')
        jplines = jp.split('\n')
        boxes = [[62, 38, 358, 57], [62, 55, 358, 77]] if len(lines) == 2 else [[62, 43, 358, 74]]
        sys('icon_' + key, [label(s, t, b, 14, '#fffefe', '#1d1b39', 0.6) for s, t, b in zip(jplines, lines, boxes)], 'light_ink')
    map_jp = _ptp_config.value('map_jp_314949c8f3')
    map_ch = _ptp_config.value('map_ch_f5ffc542d6')
    for i, (jp, ch) in enumerate(zip(map_jp, map_ch)):
        sys(f'map_gen_btn_{i}', states(jp, ch, [[35, 9, 123, 31], [35, 53, 123, 75]], 13, colors=[('#602516', '#e1b365'), ('#c22c10', '#fff4c3')]), 'brown_ink')
    for i, (jp, ch) in enumerate(zip(['赤薔薇寮', '帽子屋寮', '遊園地寮', '塔'], ['红蔷薇宿舍', '帽子屋宿舍', '游乐园宿舍', '塔'])):
        sys(f'map_par_btn_{i}', states(jp, ch, [[69, 12, 199, 48], [69, 76, 199, 112]], 20, colors=[('#201917', '#fff7dd'), ('#0c4547', '#e6ffff')], stroke_width=1), 'dark_ink')
    sys('charasel_headline_gen', [label('誰に会いたいですか？', '想见谁呢？', [65, 16, 285, 46], 20), label('Whom do you want to see?', '请选择想见的角色', [75, 45, 275, 65], 12)], 'brown_ink')
    sys('charasel_headline_par', [label('どこに移動しますか？', '要去哪里？', [37, 5, 218, 37], 18, '#3f3829', '#e5dbc2', 0.5)], 'dark_ink')
    sys('map_par_bg', [label('どこの寮に滞在しますか？', '要住在哪座宿舍？', [162, 12, 357, 42], 17, '#342b1b', '#f4e8c8', 0.5)], 'dark_ink')
    card_places = _ptp_config.value('card_places_14254cd97e')
    for key, (jp, ch) in card_places.items():
        sys('charasel_par_' + key, states(jp, ch, [[12, 103, 139, 140], [12, 325, 139, 362]], 21, colors=[('#381c08', '#f5d16d'), ('#281547', '#fffdf8')], stroke_width=1.2), 'card_place')
    english = {'ace': 'Ace', 'blood': 'Blood', 'boris': 'Boris', 'deedam': 'Tweedle-Dum', 'elliot': 'Elliot', 'gowland': 'Gowland', 'gray': 'Gray', 'julius': 'Julius', 'nightmare': 'Nightmare', 'peter': 'Peter', 'pierce': 'Pierce', 'vivaldi': 'Vivaldi'}
    for key, en in english.items():
        ch = CHARACTERS[key][1]
        bottom = '迪伊' if key == 'deedam' else ch
        top = '达姆' if key == 'deedam' else ch
        labs = []
        for dy, fill in [(0, '#81620e'), (222, '#65300e')]:
            labs += [label(en, top, [10, 5 + dy, 126, 23 + dy], 12, fill, '#f2e2a1', 0.2), label('Tweedle-Dee' if key == 'deedam' else en, bottom, [10, 199 + dy, 126, 216 + dy], 12, fill, '#f2e2a1', 0.2, rotation=180)]
        sys('charasel_gen_' + key, labs, 'card_name')
    for key, (jp, ch) in CHARACTERS.items():
        if key == 'mob':
            continue
        sys('cgm_btn_' + key, states(jp, ch, [[1, 39, 61, 61], [1, 101, 61, 123]], 9, colors=[('#4b2810', '#c99a25'), ('#4b2810', '#d3a62e')], stroke_width=0.3), 'gear_name')
        labs = [label(jp, ch, [25, 8, 110, 34], 15, '#851b27', '#ffe477', 0.8), label('達成率', '完成度', [119, 8, 197, 34], 15, '#851b27', '#ffe477', 0.8), label('P.', '页', [274, 8, 307, 34], 15, '#851b27', '#ffe477', 0.8)]
        sys('cgm_chhead_' + key, labs, 'header_ink')
    for key, jp, ch in [('cg', 'CG鑑賞', 'CG鉴赏'), ('memory', 'シーン回想', '剧情回想')]:
        sys('cgm_head_' + key, [label(jp, ch, [24, 8, 116, 34], 15, '#851b27', '#ffe477', 0.8), label('達成率', '完成度', [119, 8, 197, 34], 15, '#851b27', '#ffe477', 0.8)], 'header_ink')
    for directory in ['image/memory', 'image/sysimage']:
        for name, jp, ch in [('cgm_thumb_comp', 'Complete!', '全收集寄语'), ('cgm_thumb_otsu', 'Congratulation!', '通关寄语')]:
            add(directory + '/' + name + '.gim', [label(jp, ch, [2, 26, 106, 55], 12, '#ead7b8', '#5b1915', 0.8)], 'caption_ink')
        for direction in ['l', 'r']:
            for suffix, jp, ch in [('gen', '原作', '原作'), ('par', '学園', '学园')]:
                key = f'cgm_arraw{direction}_{suffix}'
                box = [4, 1, 31, 17] if direction == 'l' else [23, 1, 49, 17]
                sysbox = [box, [box[0], 20, box[2], 36]]
                add(directory + '/' + key + '.gim', states(jp, ch, sysbox, 10), 'button_ink')
    plates = _ptp_config.value('plates_3d1b462614')
    for key, entries in plates.items():
        labs = []
        for dy in (0, 48):
            for jp, ch, box, size in entries:
                shifted = [box[0], box[1] + dy, box[2], box[3] + dy]
                labs.append(label(jp, ch, shifted, size, '#63341e' if box[0] < 125 else '#302417', '#ecdbb3' if dy else '#bba27d', 0.5 if box[0] < 125 else 0.25))
        sys('option_plate_' + key, labs, 'settings_ink')
    sys('option_vplate', states('音声', '语音', [[17, 12, 121, 33], [17, 60, 121, 81]], 16, colors=[('#63341e', '#bba27d'), ('#63341e', '#ecdbb3')]) + [label(jp, ch, [x, y, x + 36, y + 21], 12, '#302417', '#d4bd91', 0.25) for y in (12, 60) for x, jp, ch in [(145, 'ON', '开启'), (209, 'OFF', '关闭')]], 'settings_ink')
    entries = [('音量', '音量', [25, 9, 78, 30], 15), ('SystemVolume', '系统音量', [128, 53, 234, 78], 16), ('BackGroundMusic', '背景音乐', [97, 91, 234, 116], 16), ('SoundEffect', '音效音量', [132, 124, 234, 143], 16)]
    labs = []
    for dy in (0, 144):
        for jp, ch, box, size in entries:
            labs.append(label(jp, ch, [box[0], box[1] + dy, box[2], box[3] + dy], size, '#63341e' if jp == '音量' else '#fff0c8', '#d6ad67' if jp == '音量' else '#bf8a45', 0.5))
    sys('option_plate_volume', labs, 'volume_ink')
    for key, jp, ch in [('bgm', 'BGM', '音乐'), ('kouka', '効果音', '音效'), ('sys', 'システム', '系统')]:
        sys('option_onryo_' + key, states(jp, ch, [[0, 0, 59, 16], [0, 16, 59, 32]], 13, colors=[('#414141', '#555555'), ('#673016', '#ffefcc')], stroke_width=0.6), 'transparent')
    for key, (jp, ch) in CHARACTERS.items():
        if key == 'other':
            continue
        sys('option_vname_' + key, states(jp, ch, [[1, 0, 90, 25], [1, 50, 90, 75]], 12, colors=[('#575354', '#fffefb'), ('#ffe23c', '#ad0c5f')], stroke_width=0.7), 'transparent')
    sys('option_bg', [label('OPTION', '设置', [201, 0, 285, 26], 19, '#803b1b', '#fff8db', 0.6)], 'brown_ink')
    sys('nowloading', [label('Now Loading...', '读取中……', [1, 1, 141, 24], 18, '#ffd94a', '#a83312', 1)], 'transparent')
    for key in ['save_empty', 'save_empty_gen', 'save_empty_par']:
        sys(key, [label('EMPTY', '空存档', [5, 27, 140, 65], 30, '#41413f', '#a09e97', 0.6)], 'empty_overlay')
    for key in ['title_load_1', 'title_load_2']:
        labs = []
        for i, (jp, ch) in enumerate(title[:5] + [title[5] if key.endswith('1') else title[6]]):
            labs.append(label(jp, ch, [318, 106 + i * 27, 397, 126 + i * 27], 11))
        sys(key, labs, 'button_ink')
    return records

def main():
    rows = make_catalog()
    donor = defaultdict(set)
    with sqlite3.connect(BASE / 'donor.sqlite') as con:
        for rid, source, value in con.execute('SELECT id,source,machineTrans FROM artificialtrans'):
            target = json.loads(value or '{}').get('rengong')
            if target:
                donor[normalized(source)].add((rid, target))
    ledger = []
    for row in rows.values():
        for i, item in enumerate(row['labels']):
            candidates = sorted(donor.get(normalized(item['source']), set()))
            same = [(rid, text) for rid, text in candidates if text == item['text']]
            provenance = 'provided_sqlite.rengong_exact_context_confirmed' if same else 'current_model_direct_translation_with_reviewed_game_glossary'
            ledger.append(dict(source=item['source'], translation=item['text'], member=row['source'], label_index=i, provenance=provenance, donor_exact_candidates=[dict(id=rid, translation=t) for rid, t in candidates], translation_api_called=False))
    audit = WORK / 'text_audit'
    save(audit / 'image_translation_catalog.json', {'font_style': 'approved v5', 'clean_before_type_required': True, 'source_count': len(rows), 'label_count': len(ledger), 'images': list(rows.values()), 'runtime_tested': False})
    (audit / 'image_translations.jsonl').write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in ledger)), encoding='utf-8')
    excluded = []
    for p in sorted((WORK / 'original_images').rglob('*.gim')):
        relative = p.relative_to(WORK / 'original_images').as_posix()
        if relative not in rows:
            excluded.append({'source': relative, 'disposition': 'preserve_original', 'reason': 'nontext art/effect/frame/pointer/digits/clock or original logo attribution'})
    save(audit / 'image_untouched_inventory.json', excluded)
    progress(f'已建立非CG图片转录/翻译与清字配方：{len(rows)}张图片、{len(ledger)}处文字/状态；其余{len(excluded)}张候选登记保留原因。当前模型直接补译并保留既定姓名译法，译库精确候选逐项存证，未调用其他翻译API。下一步先输出无字底图审阅。')
if __name__ == '__main__':
    main()
