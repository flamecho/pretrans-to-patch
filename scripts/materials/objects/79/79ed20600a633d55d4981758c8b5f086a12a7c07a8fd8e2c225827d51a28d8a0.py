import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
from collections import Counter
import json
import re
import struct
import sqlite3
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_1aa249a39e'))

def strings(blob):
    result = []
    for match in re.finditer(b'[\\x20-\\x7e\\x80-\\xff]{4,}', blob):
        try:
            text = match.group().decode('cp932')
        except UnicodeDecodeError:
            continue
        if re.search('[\\u3040-\\u30ff\\u4e00-\\u9fff]', text):
            result.append({'offset': match.start(), 'text': text})
    return result

def main():
    data = (WORK / 'original/PSP_GAME/USRDIR/DATA.DAT').read_bytes()
    inv = json.loads((REPORT / 'resource-inventory.json').read_text(encoding='utf-8'))['entries']
    summary = []
    for item in inv:
        if not item['size'] or item['name'].endswith('.at3'):
            continue
        blob = data[item['offset']:item['offset'] + item['size']]
        head = blob[:4]
        if head == b'RIFF':
            continue
        candidates = strings(blob)
        if candidates:
            summary.append({**item, 'strings': candidates})
        if item['size'] > 100000 and (not head.startswith(b'xt.')):
            print('large', item['index'], item['name'], item['size'], head.hex())
    (REPORT / 'raw-string-candidates.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print('non-audio signatures', Counter((x['magic'][:8] for x in inv if x['size'] and (not x['name'].endswith('.at3')))).most_common(18))
    print('table candidates', [(x['index'], x['size'], len(x['strings'])) for x in summary[:30]])
    for item in summary[:15]:
        print(item['index'], item['strings'][:12])
    elf = (WORK / 'original/EBOOT.elf').read_bytes()
    elfs = strings(elf)
    (REPORT / 'executable-strings.json').write_text(json.dumps(elfs, ensure_ascii=False, indent=2), encoding='utf-8')
    print('ELF japanese', elfs[:80])
    print('ELF font/ascii', [(m.start(), m.group().decode('ascii', 'replace')) for m in re.finditer(b'[\\x20-\\x7e]{4,}', elf) if any((k in m.group().lower() for k in (b'font', b'pgf', b'.ttf', b'.tx', b'pct', b'message', b'name')))])
    db = next((WORK / 'donor').glob('*.sqlite'))
    conn = sqlite3.connect(db.as_uri() + '?mode=ro', uri=True)
    rows = conn.execute('SELECT id,source,machineTrans FROM artificialtrans').fetchall()
    conn.close()
    print('DB rows', len(rows), 'rengong', sum((bool(json.loads(x[2]).get('rengong')) for x in rows)))
if __name__ == '__main__':
    main()
