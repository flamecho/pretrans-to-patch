"""JIS-grid proxy encoding with a reversible codepoint table for native GDI."""
from pathlib import Path
import json, unicodedata, hashlib
from fontTools.ttLib import TTFont
from font_preview import index, FONTS, SETTINGS
ROOT = Path(__file__).parent

def codes():
    for a in list(range(129, 160)) + list(range(224, 240)):
        for b in list(range(64, 127)) + list(range(128, 253)):
            yield bytes((a, b))

def main():
    ledgers = [json.loads((ROOT / n).read_text('utf-8')) for n in ('translation-ledger.json', 'recap-translations.json', 'native-translation-ledger.json')]
    required = set('天地世界光明永遠約束彩雪')
    for rows in ledgers:
        for r in rows:
            required.update(r['translation'].replace('$n', ''))
    required.discard('\n')
    required.discard('\r')
    required.discard('\t')
    allcodes = list(codes())
    native = {}
    for raw in allcodes:
        try:
            c = raw.decode('cp932')
        except UnicodeError:
            continue
        if len(c) == 1:
            native[raw.hex()] = c
    reserved = {raw for raw in allcodes if raw[0] < 137}
    reserved |= {allcodes[16], allcodes[17]}
    mapping = {chr(n): bytes((n,)).hex() for n in range(1, 128)}
    occupied = set(reserved)
    for c in sorted(required):
        if ord(c) < 128:
            mapping[c] = c.encode().hex()
            continue
        try:
            raw = c.encode('cp932')
        except UnicodeError:
            continue
        if len(raw) == 2 and raw in allcodes and (index(raw) not in (16, 17)):
            mapping[c] = raw.hex()
            occupied.add(raw)
    free = [r for r in allcodes if r not in occupied]
    for c in sorted(required - set(mapping)):
        assert free, ('proxy-grid-exhausted', len(required))
        raw = free.pop(0)
        mapping[c] = raw.hex()
        occupied.add(raw)
    inverse = {h: c for c, h in mapping.items()}
    glyphs = {raw.hex(): inverse.get(raw.hex(), native.get(raw.hex(), '')) for raw in allcodes}
    cmap_by_weight = {}
    for weight in sorted({s['weight'] for s in SETTINGS}):
        f = TTFont(FONTS / f'LXGWWenKai-{weight}.ttf')
        cm = f.getBestCmap()
        cmap_by_weight[weight] = cm
        missing = sorted((c for c in required if ord(c) >= 128 and ord(c) not in cm))
        assert not missing, ('required-cmap-missing', weight, missing)
        f.close()
    for h, c in list(glyphs.items()):
        if c and any((ord(c) not in cm for cm in cmap_by_weight.values())):
            assert c not in required, (h, c)
            glyphs[h] = ''
    out = dict(format='JIS proxy / low-nibble-first IMG26', glyph_count=8836, cell_bytes=338, required_count=len(required), mapping=mapping, glyphs=glyphs, reserved_slots=[16, 17], font16_cache='expand to full 8836 cells in added PE section')
    (ROOT / 'charset.json').write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print('REQUIRED', len(required), 'PROXY_ASSIGNED', sum((native.get(h) != c for c, h in mapping.items() if len(h) == 4)), 'NATIVE_GRID_CELLS', len(glyphs), 'NONBLANK_CHARACTERS', len(set(glyphs.values()) - {''}))

class Codec:

    def __init__(self, path=ROOT / 'charset.json'):
        self.data = json.loads(path.read_text('utf-8'))
        self.mapping = self.data['mapping']
        self.inverse = {bytes.fromhex(v): k for k, v in self.mapping.items()}

    def encode(self, s):
        out = bytearray()
        for c in s:
            if c == '\n':
                out.append(10)
            elif c == '\r':
                out.append(13)
            else:
                out.extend(bytes.fromhex(self.mapping[c]))
        return bytes(out)

    def decode(self, b):
        result = []
        i = 0
        while i < len(b):
            a = b[i]
            n = 2 if 129 <= a <= 159 or 224 <= a <= 239 else 1
            raw = b[i:i + n]
            if raw == b'\n':
                result.append('\n')
            else:
                result.append(self.inverse[raw])
            i += n
        return ''.join(result)
if __name__ == '__main__':
    main()
