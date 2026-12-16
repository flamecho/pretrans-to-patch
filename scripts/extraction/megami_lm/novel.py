import hashlib
import html
import json
from pathlib import Path
import re
import subprocess
import zlib

import sys
archive = sys.argv[1]
seven = r'INPUT_PATH Files\7-Zip\7z.exe'
prefix = 'megami1.1\\女神の天秤CG+ノベル\\'
listing = subprocess.check_output([seven, 'l', '-slt', '-sccUTF-8', archive]).decode('utf-8')
entries = [dict(pair.split(' = ', 1) for pair in section.splitlines() if ' = ' in pair)
           for section in re.split(r'\r?\n\r?\n', listing)]
members = [item for item in entries if item.get('Path', '').startswith(prefix) and item['Path'].endswith('.html')]
assert [item['Path'][len(prefix):] for item in members] == [f'html\\{num:02}.html' for num in [*range(1, 14), 40]] + ['index.html']
data = subprocess.check_output([seven, 'e', '-so', archive, prefix + '*.html', '-r'])
rows = []
for number, item in enumerate(members, 1):
    size = int(item['Size'])
    raw, data = data[:size], data[size:]
    assert f'{zlib.crc32(raw):08X}' == item['CRC']
    page = raw.decode('cp932')
    source = item['Path']
    sha = hashlib.sha256(raw).hexdigest()
    if number > 13:
        assert ('制作スタッフ' if number == 14 else 'ENTER') in page
        print('excluded', source, sha)
        continue
    title = re.search(r'<title>([^<]+)</title>', page).group(1)
    assert title.startswith('【') and f'alt="{title}"' in page
    body = page.split('<Td Align="left">')[1].split('<a ')[0]
    body = re.sub(r'<!--.*?-->', '', body, flags=re.S)
    paragraphs = [part.strip(' \r\n\t') for part in re.split(r'(?:<br>[ \t\r\n]*){2,}', body)]
    paragraphs = [part for part in paragraphs if part and part != '<br>']
    for position, text in enumerate([title, *paragraphs]):
        row = dict(source=source, kind='novel_title' if not position else 'novel', paragraph=position, sha256=sha)
        if number == 9 and text == '「何をしているんだ。クレア。タカヤ」<':
            row['raw'] = text
            text = text[:-1]
            print('extra < before br', number, position)
        assert not re.search(r'[<>\r\n\t]', text), repr(text)
        row['text'] = html.unescape(text)
        rows.append(row)
    print(number, title, len(paragraphs))
assert not data and sum('raw' in row for row in rows) == 1
Path('novel.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
print(len(rows), 'rows')
