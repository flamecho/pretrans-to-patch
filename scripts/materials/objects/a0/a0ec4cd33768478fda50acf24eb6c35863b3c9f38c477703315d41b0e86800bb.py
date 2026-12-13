"""Read original BWS display tables, fonts and STCM string objects."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import struct
from prepare_bws_translation import CPK, bws
from bws_stcm_rewrite import layout, u
from bws_ffu_font import read_uf, utf8key
from gstl_native import read
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_61fbca8a8f')
JP = re.compile('[\\u3040-\\u30ff\\u3400-\\u9fff]')

def strings(blob):
    for pos in range(56, len(blob) - 4, 4):
        length = u(blob, pos - 4)
        if not (4 <= length <= 65536 and length % 4 == 0 and (pos + length <= len(blob))):
            continue
        if (u(blob, pos - 28), u(blob, pos - 20), u(blob, pos - 16), u(blob, pos - 8)) != (97, 16, 0, 1):
            continue
        end = blob.find(0, pos, pos + length)
        if end < 0 or any(blob[end:pos + length]):
            continue
        try:
            text = blob[pos:end].decode('utf-8')
        except UnicodeError:
            continue
        yield {'text_offset': pos, 'length': length, 'id': u(blob, pos - 24), 'op': u(blob, pos - 56), 'text': text}

def main():
    tables = {}
    for leaf in ('DATA.cpk', 'SYSTEM.cpk'):
        archive = CPK(str(WORK / 'resources/CONTENTS' / leaf))
        print('ARCHIVE', leaf, len(archive.entries))
        for entry in archive.entries:
            path = entry['name']
            if path.startswith('DATABASE/') or 'font' in path.lower():
                print('MEMBER', path, entry['ExtractSize'])
                blob = archive.raw(entry)
                output = WORK / 'display_source' / leaf / path
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_bytes(blob)
                if path.endswith('.gstr'):
                    data = read(blob)
                    tables[path] = data['rows']
                    print('TABLE', path, len(data['rows']))
                    for row in data['rows']:
                        print('ROW', row['key'], repr(row['value']))
                if path.endswith('.ffu'):
                    font = read_uf(blob)
                    print('FONT', path, len(font.glyphs), font.header.hex(), font.prefix[:72].hex(), Counter((h for w, h, p in font.glyphs)), 'utf8', utf8key('あ') in font.mapping, 'cp932', int.from_bytes('あ'.encode('cp932'), 'big') in font.mapping)
        archive.f.close()
    (WORK / 'display_tables.json').write_text(json.dumps(tables, ensure_ascii=False, indent=2), encoding='utf-8')
    names = Counter()
    rows = []
    classes = Counter()
    for path in (WORK / 'scripts').rglob('*.DAT'):
        blob = path.read_bytes()
        if not blob.startswith(b'STCM2L'):
            continue
        relative = path.relative_to(WORK / 'scripts').as_posix()
        for row in strings(blob):
            text = row['text']
            if row['op'] == 1212:
                names[text] += 1
            if JP.search(text) or '#Name' in text:
                rows.append({'file': relative, **row})
                classes[hex(row['op'])] += 1
    (WORK / 'display_script_strings.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
    (WORK / 'nameplate_inventory.json').write_text(json.dumps(dict(names), ensure_ascii=False, indent=2), encoding='utf-8')
    print('NAMES', len(names), sum(names.values()), json.dumps(dict(names), ensure_ascii=False))
    print('CLASSES', classes)
    for row in rows:
        if 'フィオナ' in row['text'] or row['file'].endswith(('/0.DAT', '/1-60.DAT', '/1100.DAT')):
            print('SPECIAL', row)
    native = (WORK / 'main.flat').read_bytes()
    for needle in ('msgfont', 'sysfont', 'window', 'message', 'フィオナ', 'Name[', 'strSystem', 'strName', 'Font', 'font'):
        hits = [m.start() for m in re.finditer(re.escape(needle.encode()), native)]
        print('NATIVE', needle, [hex(p) for p in hits[:20]])
if __name__ == '__main__':
    main()
