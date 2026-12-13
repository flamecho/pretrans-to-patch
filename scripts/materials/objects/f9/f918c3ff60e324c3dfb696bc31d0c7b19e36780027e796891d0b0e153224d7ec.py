"""BWS display-only supplements; human DB matches take precedence."""
import _ptp_source_config_ddac50ad89 as _ptp_config
import re
import unicodedata
NAMES = _ptp_config.value('names_135c669999')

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
SYSTEM = _ptp_config.value('system_daf24e2374')
NAME_ENTRY = _ptp_config.value('name_entry_9ce29ab15a')
GAME = _ptp_config.value('game_f63ae0b3b0')
OPTION = _ptp_config.value('option_5397ba5c94')
SWITCH_TEXT = _ptp_config.value('switch_text_deb19df79f')
INIT_DISPLAY = _ptp_config.value('init_display_1f29c72045')
NOTICE = _ptp_config.value('notice_2a68ea0936')
