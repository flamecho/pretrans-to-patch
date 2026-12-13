"""Inventory decoded SVG text/font roles without modifying resources."""
from pathlib import Path
from collections import Counter
import json
import re
import sys
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK))
from intake_grimmdc import REPORT, save

def decode(raw):
    if raw.startswith((b'\xff\xfe', b'\xfe\xff')):
        return ('utf-16', raw.decode('utf-16'))
    if raw.startswith(b'\xef\xbb\xbf'):
        return ('utf-8-sig', raw.decode('utf-8-sig'))
    if raw[1:2] == b'\x00':
        return ('utf-16-le', raw.decode('utf-16-le'))
    for encoding in ('utf-8', 'cp932'):
        try:
            return (encoding, raw.decode(encoding))
        except UnicodeDecodeError:
            pass
    raise ValueError('Unknown source encoding')

def main():
    root = WORK / 'structured-resources'
    rows = []
    snippets = []
    for path in sorted(root.rglob('*.svg')):
        encoding, text = decode(path.read_bytes())
        fonts = re.findall('font[^\\s<>]{0,25}\\s*=\\s*[\\\'\\"][^\\\'\\"]*[\\\'\\"]|font[^;\\s:<>]{0,25}\\s*:[^;\\"<>]*', text, re.I)
        member = path.relative_to(root).as_posix()
        if fonts:
            rows.append({'member': member, 'encoding': encoding, 'font_attributes': fonts})
        if any((part in member for part in ('messageframe/', 'messagebox/', 'select/', 'extraitem/'))):
            for line in text.splitlines():
                if any((key in line.lower() for key in ('font', '<text', 'text:', 'stroke', 'tspan', '<frame'))):
                    snippets.append({'member': member, 'line': line})
        decoded = WORK / 'decoded-ui' / path.relative_to(root)
        decoded.parent.mkdir(parents=True, exist_ok=True)
        decoded.write_text(text, encoding='utf8')
    counts = Counter((attribute for row in rows for attribute in row['font_attributes']))
    save(REPORT / 'svg-font-attributes.json', rows)
    save(REPORT / 'svg-font-snippets.json', snippets)
    print(json.dumps({'font_attribute_counts': dict(counts), 'font_resource_files': len(rows)}, ensure_ascii=False, indent=2))
    for row in snippets[:50]:
        print(row['member'], row['line'])
if __name__ == '__main__':
    main()
