"""Authored fixed-slot native UI translations; controls and placeholders are frozen."""
import json
from pathlib import Path
import re
WORK = Path(__file__).resolve().parent.parent
TOKEN = re.compile('(#[A-Za-z]+\\[[^]]*\\]|#n)')

def main():
    translations = {}
    for row in (WORK / 'sources/native_segments_authored.tsv').read_text(encoding='utf-8').splitlines():
        source, target = row.split('\t')
        translations[source.strip()] = target
    selected = json.loads((WORK / 'reports/native_visible_selected.json').read_text(encoding='utf-8'))
    missing = []
    for r in selected:
        pieces = TOKEN.split(r['source'])
        out = []
        for piece in pieces:
            if not piece or piece.startswith('#') or (not re.search('[\u3040-ヿ一-鿿]', piece)):
                out.append(piece)
                continue
            target = translations.get(piece.strip())
            if target is None:
                missing.append((hex(r['va']), piece))
                out.append(piece)
            else:
                out.append(target)
        target = ''.join(out)
        assert TOKEN.findall(r['source']) == TOKEN.findall(target)
        printf = '%[-+0 #]*[0-9]*(?:\\.[0-9]+)?[sdifuxX]'
        assert re.findall(printf, r['source']) == re.findall(printf, target)
        r['target_frozen'] = target
        r['translation_method'] = 'direct_authored_native_segments'
    (WORK / 'reports/native_translations_frozen.json').write_text(json.dumps(selected, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(dict(records=len(selected), missing=missing), ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
