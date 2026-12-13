"""Directly authored Simplified Chinese for native displayed literals.

Offsets and source strings are bound to this ELF; this is not a generic rule.
"""
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from pathlib import Path
import json
import re
from script_native import W
BODY = _ptp_config.value('body_0909e9c0f9')

def collect():
    elf = (W / 'EBOOT.elf').read_bytes()
    rows = []
    for offset, body in BODY.items():
        end = elf.index(0, offset)
        original = elf[offset:end].decode('cp932')
        prefix = re.match('^(?:#[A-Za-z]+\\[[^\\]]*\\])*', original)[0]
        target = prefix + body
        old_controls = re.findall('#[A-Za-z]+(?:\\[[^\\]]*\\])?', original)
        new_controls = re.findall('#[A-Za-z]+(?:\\[[^\\]]*\\])?', target)
        assert old_controls == new_controls, (hex(offset), original, target, old_controls, new_controls)
        assert re.findall('%[-+0-9.*]*[a-zA-Z]', original) == re.findall('%[-+0-9.*]*[a-zA-Z]', target)
        rows.append(dict(offset=offset, source=original, target=target, encoding='native_cp932_map', original_bytes=end - offset, capacity=end - offset + 1, provenance='direct_model_translation'))
    offset = 2291996
    end = elf.index(0, offset)
    assert elf[offset:end].decode('utf8') == 'セーブデータ'
    rows.append(dict(offset=offset, source='セーブデータ', target='存档数据', encoding='utf8', original_bytes=end - offset, capacity=end - offset + 1, provenance='direct_model_translation'))
    system = 'システムデータ'
    offset = elf.index(system.encode('utf8'), 2291712, 2291996)
    end = elf.index(0, offset)
    assert elf[offset:end].decode('utf8') == system
    rows.append(dict(offset=offset, source=system, target='系统数据', encoding='utf8', original_bytes=end - offset, capacity=end - offset + 1, provenance='direct_model_translation'))
    title = 'ガーネット・クレイドル ポータブル ～鍵の姫巫女～'
    source = title + 'のシステムデータです'
    offset = elf.index(source.encode('utf8'), 2291712, 2291996)
    end = elf.index(0, offset)
    rows.append(dict(offset=offset, source=source, target=title + '的系统数据', encoding='utf8', original_bytes=end - offset, capacity=end - offset + 1, provenance='direct_model_translation', proper_game_title_preserved=True))
    folder = W / 'translation'
    (folder / 'native_ui_frozen.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('directly translated native literals:', len(rows))
    return rows
if __name__ == '__main__':
    collect()
