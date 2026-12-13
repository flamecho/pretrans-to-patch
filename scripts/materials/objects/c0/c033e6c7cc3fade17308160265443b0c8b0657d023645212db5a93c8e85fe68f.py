"""Reviewed nameplates, default name and managed UI additions for Volonte."""
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter
import copy
import json
import re
import struct
import UnityPy
DEFAULT_SOURCE = 'フィエナ'
DEFAULT_TARGET = '菲耶娜'
DEFAULT_CONDITION = 'g_name=="' + DEFAULT_SOURCE + '"||g_name=="Fiena"'
LOCALIZED_DEFAULT_CONDITION = DEFAULT_CONDITION + '||g_name=="' + DEFAULT_TARGET + '"'
NAMES = _ptp_config.value('names_b0e0215f1b')
UI = _ptp_config.value('ui_5fc06d8c59')

def localize_default_condition(tree):
    changed = 0
    for ref in tree['references']['RefIds']:
        if ref['type']['class'] != 'BeginIf':
            continue
        expr = ref['data']['Expression']
        if expr['value'] != DEFAULT_CONDITION:
            continue
        assert expr['hasValue'] == 1 and len(expr['raw']['parts']) == 1
        part = expr['raw']['parts'][0]
        assert part == {'id': '', 'text': DEFAULT_CONDITION, 'expression': ''}, part
        expr['value'] = LOCALIZED_DEFAULT_CONDITION
        part['text'] = LOCALIZED_DEFAULT_CONDITION
        changed += 1
    return changed

def serialized_string(s):
    b = s.encode('utf-8')
    out = struct.pack('<I', len(b)) + b
    return out + b'\x00' * (-len(out) % 4)

def patch_resources(blob, tables, lookup):
    env = UnityPy.load(blob)
    events = []
    chars = set()
    expected = {}
    name_map = {}
    counts = Counter()
    seen = set()
    for obj in env.objects:
        if obj.type.name != 'TextAsset':
            continue
        data = obj.read_typetree()
        name = data['m_Name']
        text = data['m_Script']
        if isinstance(text, bytes):
            text = text.decode('utf-8')
        if name not in ('CharacterNames', 'DefaultUI', 'Script') or text.startswith('; Japanese <ja> to English <en>'):
            continue
        lines = []
        changed = False
        for line in text.splitlines(keepends=True):
            m = re.fullmatch('([^:\\r\\n]+:[ \\t]*)([^\\r\\n]*)(\\r?\\n)?', line)
            if not m:
                lines.append(line)
                continue
            prefix, source, ending = m.groups()
            key = prefix.split(':', 1)[0]
            target = None
            if name == 'CharacterNames':
                assert key in NAMES, key
                vals = lookup(source, tables, Counter())
                target = next(iter(vals)) if vals and len(vals) == 1 and (source != '{g_name}') else NAMES[key]
                assert target == NAMES[key], (key, target, NAMES[key])
                name_map[source] = target
                counts['nameplates_checked'] += 1
            elif name == 'DefaultUI':
                assert key in UI, key
                vals = lookup(source, tables, Counter())
                target = next(iter(vals)) if vals and len(vals) == 1 else UI[key]
                seen.add(key)
                counts['managed_ui_fields'] += 1
            elif key == 't_name':
                assert source == DEFAULT_SOURCE
                target = DEFAULT_TARGET
                counts['default_names'] += 1
            if target is None:
                lines.append(line)
                continue
            assert not any((c in target for c in '\r\n\x00'))
            chars.update(map(ord, re.sub('<[^>]*>', '', target)))
            events.append({'asset': name, 'key': key, 'source': source, 'translation': target, 'origin': '已有人工译文' if tables[0].get(source) == {target} else '2026-11-21 用户授权补译；姓名依照同作人工译文用词，系统提示按原字段翻译'})
            lines.append(prefix + target + (ending or ''))
            changed |= target != source
        if changed:
            data['m_Script'] = ''.join(lines)
            obj.save_typetree(data)
            expected[obj.path_id] = data
    assert seen == set(UI), seen ^ set(UI)
    assert counts['nameplates_checked'] == 57 and counts['default_names'] == 1
    obj = next((o for o in env.objects if o.path_id == 399))
    raw = obj.get_raw_data()
    assert b'CharactersConfiguration' in raw[:80]
    changes = []
    for source, target in name_map.items():
        if source == target or source == '{g_name}':
            continue
        before = serialized_string(source)
        after = serialized_string(target)
        for m in re.finditer(re.escape(before), raw):
            assert m.start() % 4 == 0
            changes.append((m.start(), before, after))
    parts = []
    cursor = 0
    for pos, before, after in sorted(changes):
        assert pos >= cursor
        parts.extend((raw[cursor:pos], after))
        cursor = pos + len(before)
    parts.append(raw[cursor:])
    new = b''.join(parts)
    undo = []
    old_cursor = new_cursor = 0
    for pos, before, after in sorted(changes):
        gap = pos - old_cursor
        undo.extend((new[new_cursor:new_cursor + gap], before))
        old_cursor = pos + len(before)
        new_cursor += gap + len(after)
    undo.append(new[new_cursor:])
    assert b''.join(undo) == raw
    obj.set_raw_data(new)
    counts['fallback_name_fields'] = len(changes)
    output = next(iter(env.files.values())).save()
    check = UnityPy.load(output)
    objects = {o.path_id: o for o in check.objects}
    assert objects[399].get_raw_data() == new
    for pid, value in expected.items():
        assert objects[pid].read_typetree() == value
    return (output, chars, events, dict(counts))

def localize_static_ui(env, tables, lookup, counts, events):
    """Only actual TMP text fields, preserving object names and resource IDs."""
    for obj in env.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        try:
            d = obj.read_typetree()
        except Exception:
            continue
        if 'm_text' not in d:
            continue
        s = d['m_text']
        t = None
        if s == DEFAULT_SOURCE:
            t = DEFAULT_TARGET
        elif s == 'オリヴィエ':
            t = NAMES['vivi']
        elif s == '閲覧':
            t = '查看'
        elif s == 'プロローグ':
            t = '序章'
        elif s == '年齢：19歳\n身長：165cm\n好き：妹と弟、自然観察\r\n嫌い：病気\r\n余暇：本を読む。\r':
            t = '年龄：19岁\n身高：165cm\n喜欢：弟弟妹妹、观察自然\r\n讨厌：疾病\r\n闲暇：读书。\r'
        elif re.search('[\u3040-ヿ]', s):
            vals = lookup(s, tables, Counter())
            if vals and len(vals) == 1:
                t = next(iter(vals))
        if t is not None and t != s:
            d['m_text'] = t
            obj.save_typetree(d)
            counts['static_ui_fields'] += 1
            events.append({'object': obj.path_id, 'source': s, 'translation': t, 'origin': '2026-11-21 用户授权；沿用同作人工译文/对应界面标签'})
