"""Read FD's original display commands without the legacy export filters."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
import re
from audit_mouju import frames
from mouju_dialogue_reflow import CLOSE, PIECES, STANDARD_STEP, current_positions, group_fields, reflow, text_field
from mouju_display_translations import ACTORS
from mouju_snow_text import DAILY_OPENING, DAILY_TUTORIAL, FREE_TUTORIAL, OPENING, STORY_SELECT
from mouju_targets import MARK
from prepare_bws_translation import norm
from stcm_typed_rewrite import u
CAPTURE = '.screenshots/Mouju_20261123_210850_FD.png'
LEFT, RIGHT = (176, 1430)
LIMIT = (RIGHT - LEFT) / STANDARD_STEP
KANA = re.compile('[ぁ-ゖァ-ヺ]')
UNLOCK = re.compile('\\s*Ｎｅｗ\u3000Ｓｃｅｎａｒｉｏ！\\s*(\\S+?)のサイドストーリー３＆４、')
BONUS_CHOICE = '本編（舞踏会共通）'
SHAPE = '男のみぞおちにシルビオの膝が沈み、その身体はくの字に折れ曲がった。'

def displayed(original, current, group, positions, commands):
    values = []
    for field, _, _, _, owner in group:
        index, = (index for index in range(commands[owner][1]) if u(original, owner + 12 + 12 * index) == field)
        values.append(text_field(current, positions[owner], index))
    return values

def decision(file, index, source, current, free_start, databases):
    if file == '50':
        fallback = STORY_SELECT[index]
    elif file == '100' and index < len(OPENING):
        fallback = OPENING[index]
    elif file == '900':
        fallback = DAILY_TUTORIAL[index]
    elif file == '901' and index in DAILY_OPENING:
        fallback = DAILY_OPENING[index]
    elif free_start is not None and free_start <= index < free_start + len(FREE_TUTORIAL):
        fallback = FREE_TUTORIAL[index - free_start]
    elif (match := UNLOCK.fullmatch(source)):
        return (('新剧情！', ACTORS[match[1]] + '的支线剧情３和４、'), '补译：原生解锁提示')
    elif source == BONUS_CHOICE:
        return ('本篇（舞会共通）', '补译：附加菜单')
    elif source == SHAPE:
        return (current.replace('「く」', '「弓」'), '保留人工校对译文，以中文表述身体弯曲')
    else:
        fallback = None
    for tag, exact, normalized in databases:
        candidates = exact.get(source) or normalized.get(norm(source), ())
        if len(candidates) == 1:
            return (next(iter(candidates)), tag)
    if fallback is not None:
        return (fallback, '补译：FD 原文与剧情上下文')
    raise ValueError((file, index, source, current))

def targets(original_path, current, additions, measure, databases):
    original = original_path.read_bytes()
    positions, inserted, commands = current_positions(original, current, additions)
    raw_rows = frames(original_path)
    file = original_path.name
    free_start = next((index for index, row in enumerate(raw_rows) if row['source'].startswith('フリーモフモフシステム２．５（ＦＭＭＳ）チュートリアル')), None)
    if file == '100':
        assert [row['records'][0][4] for row in raw_rows[:2]] == [123272, 123640]
    if free_start is not None:
        assert 'タッチ操作' in raw_rows[free_start + len(FREE_TUTORIAL) - 1]['source']
    edits, entries, coverage = ({}, [], Counter())
    for index, row in enumerate(raw_rows):
        for group in (row['records'], *row['alternates']):
            source = row['source']
            fields = displayed(original, current, group, positions, commands)
            current_text = MARK.sub('', ''.join((text for _, text in fields)))
            coverage['scanned_message_variants'] += 1
            if not KANA.search(current_text) and current_text != BONUS_CHOICE:
                continue
            assert not row['alternates'], (file, index, source)
            translation, origin = decision(file, index, source, current_text, free_start, databases)
            assert not KANA.search(''.join(translation)), (source, translation)
            is_menu = commands[group[0][4]][0] == 1231
            if not is_menu:
                fields = group_fields(original, current, group, positions, inserted, commands)
                assert fields is not None, (file, source)
            prefixes = []
            for _, current_part in fields:
                assert all((mark == '#Color[0]' for mark in MARK.findall(current_part))), (file, current_part)
                assert current_part.count('#Color[0]') <= 1
                prefixes.append('#Color[0]' if current_part.startswith('#Color[0]') else '')
            lengths = tuple(translation) if isinstance(translation, tuple) else (translation,)
            assert len(lengths) <= len(fields)
            parts = [prefix + (lengths[slot] if slot < len(lengths) else '') for slot, prefix in enumerate(prefixes)]
            if not isinstance(translation, tuple) and (not is_menu):
                parts, status = reflow(parts, measure, LIMIT, CLOSE + '—')
                assert status not in ('原槽不足', '专用控制', '全部为空'), (file, source, translation, status)
            for (field, previous), replacement in zip(fields, parts, strict=True):
                assert MARK.findall(previous) == MARK.findall(replacement)
                assert sum((measure(token) for token in PIECES.findall(replacement))) <= LIMIT + 1e-06, (file, replacement)
                visible = MARK.sub('', replacement).strip()
                assert not visible or visible[0] not in CLOSE + '—', (file, source, replacement)
                if replacement != previous:
                    assert edits.setdefault(field, replacement) == replacement
            assert not KANA.search(MARK.sub('', ''.join(parts)))
            coverage['supplemented_messages'] += 1
            entries.append(dict(file='SCRIPT/' + file, native_page=hex(group[0][4]), source=source, target=translation, rendered=parts, origin=origin))
    return (edits, entries, coverage)
