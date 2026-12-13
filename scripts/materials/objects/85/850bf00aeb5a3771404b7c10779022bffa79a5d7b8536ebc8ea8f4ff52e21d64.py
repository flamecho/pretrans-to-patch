"""BWS display-only supplements; human DB matches take precedence."""
import _ptp_source_config_e4007157ff as _ptp_config
import re
import unicodedata
NAMES = _ptp_config.value('names_19997b87bd')

def nameplate(source):
    if source in NAMES:
        return NAMES[source]
    result = []
    for part in re.split('([＆・])', source):
        if part in NAMES:
            result.append(NAMES[part])
            continue
        match = re.fullmatch('(.*?)([０-９Ａ-Ｚ]+)', part)
        if match and match[1] in NAMES:
            result.append(NAMES[match[1]] + match[2])
        elif part.rstrip() in NAMES:
            result.append(NAMES[part.rstrip()] + part[len(part.rstrip()):])
        else:
            result.append(part)
    text = ''.join(result)
    assert not re.search('[ぁ-ゖァ-ヺー]', text), (source, text)
    text = ''.join((unicodedata.normalize('NFKC', c) if c in '０１２３４５６７８９ＡＢＣＣＫ' else c for c in text))
    return text
SYSTEM = _ptp_config.value('system_520fe45af2')
NAME_ENTRY = _ptp_config.value('name_entry_66d095b0ab')
GAME = _ptp_config.value('game_7954015b65')
OPTION = _ptp_config.value('option_624f6d9567')
SWITCH_TEXT = _ptp_config.value('switch_text_d954d8cf08')
INIT_DISPLAY = _ptp_config.value('init_display_57a36b46b1')
NOTICE = _ptp_config.value('notice_ff5174b194')
