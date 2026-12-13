"""Read-only coverage and padded glyph-fit checks for the revised samples."""
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from pathlib import Path
import hashlib
import json
import sys
W = Path(__file__).parent
sys.path.insert(0, _ptp_config.value('input_ae7af0b4d5'))
from fontTools.ttLib import TTFont
from PIL import ImageFont
from garnet_font import Font
FOLDER = Path(_ptp_config.value('input_160cf95fa7'))
FACES = {'N1': FOLDER / 'LXGWNeoZhiSongScreen.ttf', 'N2': FOLDER / 'GenRyuMin2JP-M.otf', 'B-Smooth': Path(_ptp_config.value('input_53f8aaf7fe'))}
SAMPLE = '世界時間主名前私心愛'
EXTRA = '美紅「……」。、0123456789ABCxyz'

def coverage():
    rows = json.loads((W / 'intake/database_rows.json').read_text(encoding='utf8'))
    source = set(json.loads((W / 'intake/source_character_set.json').read_text(encoding='utf8')))
    original = Font((W / 'font_original.uf').read_bytes())
    sets = {'database_translation': {c for r in rows for c in r['target'] or '' if c.isprintable() and (not c.isspace())}, 'script_source': {c for c in source if c.isprintable() and (not c.isspace()) and (not 57344 <= ord(c) <= 63743)}, 'native_repertoire': {key.to_bytes(1 if key < 256 else 2, 'big').decode('cp932') for key in original.mapping}}
    result = {}
    for name, path in FACES.items():
        font = TTFont(path)
        cmap = font.getBestCmap()
        result[name] = {'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'family': font['name'].getDebugName(1), 'style': font['name'].getDebugName(2), 'version': font['name'].getDebugName(5), 'weight': font['OS/2'].usWeightClass, 'sets': {key: {'characters': len(chars), 'missing': ''.join(sorted((c for c in chars if ord(c) not in cmap or cmap[ord(c)] == '.notdef')))} for key, chars in sets.items()}}
        font.close()
    (W / 'font_coverage_v7.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    return result
if __name__ == '__main__':
    print(json.dumps(coverage(), ensure_ascii=False, indent=2))
    original = Font((W / 'font_original.uf').read_bytes())
    for name, path in FACES.items():
        face = ImageFont.truetype(str(path), 16 * 32)
        print(name, {c: [original.record(original.index(c))[:2], [round(v / 32, 3) for v in face.getbbox(c, anchor='ls')]] for c in SAMPLE + EXTRA})
