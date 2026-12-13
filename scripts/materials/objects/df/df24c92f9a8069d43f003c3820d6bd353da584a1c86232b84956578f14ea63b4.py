"""Supplemental localized UI strings for the matched DistortedCode NSO."""
import _ptp_source_config_e4007157ff as _ptp_config
import re
from distortedcode_font import glyph_index
PROMPTS = _ptp_config.value('prompts_5368bfddea')
OPTIONS = _ptp_config.value('options_949ad69c47')
CARD_RULES = _ptp_config.value('card_rules_ba5b93df8b')
PUZZLE_CHOICES = (('再挑戦（自分で考える）', '再试一次（自己解谜）'), ('任せる（解いてもらう）', '交给对方（请对方解谜）'), ('ギブアップ（諦める）', '放弃解谜'))

def prepare_ui(native, lookup):
    literals, choices, events = ([], {}, [])
    printf = re.compile('%(?:%|\\d*\\$?[dsf])')
    for kind, entries in (('prompt', PROMPTS), ('option_help', OPTIONS), ('card_rules', CARD_RULES)):
        for offset, fallback in entries.items():
            source = native[offset:native.index(0, offset)].decode('utf-8')
            assert re.search('[ぁ-ヿ]', source) and '\x00' not in source
            translation, match = lookup(source)
            if translation is not None:
                translation = translation.strip()
            if not translation or len(translation.encode()) > len(source.encode()) or (printf.findall(translation), translation.count('\n')) != (printf.findall(source), source.count('\n')):
                translation, match = (fallback, 'supplemental')
            assert len(translation.encode()) <= len(source.encode()) and translation.count('\n') == source.count('\n'), (hex(offset), source, translation)
            assert printf.findall(translation) == printf.findall(source), (source, translation)
            assert not re.search('[\\x00-\\x09\\x0b-\\x1f]', translation), translation
            literals.append((offset, source.encode(), translation.encode()))
            events.append(dict(kind=kind, offset=offset, source=source, translation=translation, match=match))
    for operand, (source, fallback) in enumerate(PUZZLE_CHOICES, 1):
        translation, match = lookup(source)
        if not translation or re.search('[\\x00-\\x1f,#@\\\\]', translation):
            translation, match = (fallback, 'supplemental')
        suffix = f' ,z0{operand}'
        choices['NAZOTOKI', 60, operand] = (source + suffix, translation + suffix)
        events.append(dict(kind='puzzle_choice', script='NAZOTOKI', id=60, operand=operand, source=source + suffix, translation=translation + suffix, match=match))
    return (literals, choices, events)

def unicode_entries(blob):
    fields = blob.split(b'\x00')
    assert fields.pop() == b'' and len(fields) % 2 == 0
    pairs = {}
    for raw, code in zip(fields[::2], fields[1::2], strict=True):
        assert len(raw) in (2, 3) and 1 <= len(code) <= 3
        pairs.setdefault(raw.decode(), code)
    return pairs

def update_unicode_table(original, characters, encoding):
    known = unicode_entries(original)
    added = bytearray()
    count = 0
    for char in sorted(characters):
        if char.isascii():
            continue
        code = encoding[char]
        assert len(code) == 2 and glyph_index(int.from_bytes(code, 'big')), (char, code)
        if char in known:
            assert known[char] == code, (char, known[char], code)
        else:
            assert len(char.encode()) == 3
            added.extend(char.encode() + b'\x00' + code + b'\x00')
            count += 1
    return (original + added, count)
