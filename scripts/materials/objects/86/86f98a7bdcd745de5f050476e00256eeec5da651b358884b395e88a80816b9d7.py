"""Nameplate spellings reviewed against this game's supplied Chinese dialogue."""
import _ptp_source_config_e4007157ff as _ptp_config
NAMES = _ptp_config.value('names_6ac0297f55')

def prefix_translation(prefix):
    if not prefix:
        return prefix
    assert prefix.startswith('@') and prefix.endswith('@'), prefix
    key = prefix[1:-1]
    assert key in NAMES, key
    result = '@' + NAMES[key] + '@'
    assert len(NAMES[key]) <= 13
    return result
