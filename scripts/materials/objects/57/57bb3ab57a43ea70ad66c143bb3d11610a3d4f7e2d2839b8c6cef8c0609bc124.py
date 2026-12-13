"""Joint lossless alias codec and optimized native UF5 font build."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import sys
from fontTools.ttLib import TTFont
from font_raster_v2 import bake, FONT, SETTINGS
WORK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORK / 'adapters'))
from jewelic_uf import read_font, write_font, decode_record, palette

def all_targets():
    script = [json.loads(row) for row in (WORK / 'reports/translations_frozen.jsonl').read_text(encoding='utf-8').splitlines()]
    native = json.loads((WORK / 'reports/native_translations_frozen.json').read_text(encoding='utf-8'))
    tables = json.loads((WORK / 'reports/table_translations_frozen.json').read_text(encoding='utf-8'))
    return script + native + tables

def main():
    original = read_font((WORK / 'original/members/system/380').read_bytes())
    required = set('天地日月山川花草春秋')
    for row in all_targets():
        text = re.sub('#[A-Za-z_]+\\[[^\\]]*\\]|#n', '', row['target_frozen'])
        required.update(text)
    required.difference_update('\r\n\t')
    face = TTFont(FONT)
    cmap = face.getBestCmap()
    assert not [c for c in required if ord(c) not in cmap], [c for c in required if ord(c) not in cmap]
    mapping = {}
    used = set(original.mapping)
    aliases = []
    available = iter((a << 8 | b for a in range(240, 250) for b in range(64, 253) if b != 127 and a << 8 | b not in used))
    canonical = {}
    for c in sorted(required, key=ord):
        try:
            raw = c.encode('cp932')
            code = int.from_bytes(raw, 'big')
            reversible = raw.decode('cp932') == c
        except UnicodeEncodeError:
            code, reversible = (-1, False)
        if not reversible or code not in original.mapping or (code in canonical and canonical[code] != c):
            code = next(available)
            aliases.append(dict(character=c, unicode=f'U+{ord(c):04X}', code=f'{code:04X}'))
        mapping[c] = code
        canonical[code] = c
    assert len(set(mapping.values())) == len(mapping)
    codec = dict(unicode_to_code={c: f'{v:04X}' for c, v in mapping.items()}, aliases=aliases, required_characters=''.join(sorted(required, key=ord)), original_repertoire_preserved=True)
    (WORK / 'reports/alias_codec.json').write_text(json.dumps(codec, ensure_ascii=False, indent=2), encoding='utf-8')
    font = deepcopy(original)
    metrics = []
    errors = []
    for c, code in mapping.items():
        if code in original.mapping:
            index = original.mapping[code]
            w, h, flags, old = original.records[index]
        else:
            index = len(font.records)
            w, h, flags = (18, 18, 0)
            font.mapping[code] = index
            font.records.append(None)
        preserve = w == 9 or c.isspace()
        if preserve:
            metrics.append(dict(character=c, code=f'{code:04X}', policy='preserve_native_narrow_or_space'))
            continue
        try:
            pixels, row = bake(c, w, h, palette(original), True)
            assert c.isspace() or any((v != 7 for v in decode_record((w, h, flags, pixels)))), ('blank', c)
        except AssertionError as exc:
            if not 13312 <= ord(c) <= 40959 and code in original.mapping:
                metrics.append(dict(character=c, code=f'{code:04X}', policy='native_symbol_geometry_preserved', reason=str(exc)))
                continue
            errors.append(dict(character=c, code=f'{code:04X}', error=str(exc)))
            continue
        font.records[index] = (w, h, flags, pixels)
        row.update(character=c, code=f'{code:04X}', policy='optimized_vector_raster')
        metrics.append(row)
    (WORK / 'reports/font_bake_errors.json').write_text(json.dumps(errors, ensure_ascii=False, indent=2), encoding='utf-8')
    if errors:
        print(json.dumps(dict(errors=len(errors), first=errors[:20]), ensure_ascii=False, indent=2))
        return
    blob = write_font(font)
    back = read_font(blob)
    assert write_font(back) == blob
    for code, index in original.mapping.items():
        assert back.mapping[code] == index and back.records[index][:3] == original.records[index][:3]
    for c, code in mapping.items():
        assert code in back.mapping
        decoded = decode_record(back.records[back.mapping[code]])
        assert c.isspace() or any((v != 7 for v in decoded)), ('readback blank', c)
    sample = read_font((WORK / 'previews/font_raster_v2/optimized.sample.uf').read_bytes())
    for c in '天地日月山川花草春秋':
        code = mapping[c]
        assert back.records[back.mapping[code]] == sample.records[sample.mapping[code]]
    path = WORK / 'build/members/system/380'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(blob)
    report = dict(settings=SETTINGS, font_sha256=hashlib.sha256(blob).hexdigest(), bytes=len(blob), original_glyphs=len(original.records), final_glyphs=len(back.records), required_characters=len(required), missing_glyphs=0, alias_count=len(aliases), sample_pixel_identity=10, metrics=metrics, runtime_tested=False)
    (WORK / 'reports/full_font_bake.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k != 'metrics'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
