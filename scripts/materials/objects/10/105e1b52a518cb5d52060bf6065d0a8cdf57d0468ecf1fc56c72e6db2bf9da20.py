"""Static ElementParser/PB/Wait cumulative-page audit; never executes game code."""
from __future__ import annotations
import collections
import json
import re
from pathlib import Path
from project import ROOT, load, save, log
from build_translation_audit import TAG_RE, ATTR_RE
from plan_layout import CONFIGS
ACTUAL_TYPES = set(CONFIGS) - {'monologue2'}

def audit(raw, name, advances):
    book = name.startswith('book_')
    state = 'book_dialogue' if book else 'dialogue'
    cursors = collections.defaultdict(lambda: {'rows': [''], 'line': 0})
    output, ignored = ([], [])
    serial = 0

    def finish(reason):
        nonlocal cursors, serial
        for kind, data in cursors.items():
            lines = data['rows']
            while lines and (not lines[-1]):
                lines.pop()
            if not lines:
                continue
            width, rows, size = CONFIGS[kind]
            measured = [sum((advances[ord(c)] for c in line.replace('%name%', '千' * 5).replace('%family%', '千' * 5))) * size * 16 / 220 for line in lines]
            output.append({'page': serial, 'kind': kind, 'lines': lines, 'measured': measured, 'maxrows': rows, 'width': width, 'size': size, 'end': reason, 'overflow': any((line.strip() for line in lines)) and (len(lines) > rows or max(measured, default=0) > width + 0.01)})
        serial += 1
        cursors = collections.defaultdict(lambda: {'rows': [''], 'line': 0})
    for line_no, line in enumerate(raw.splitlines(), 1):
        text = line.split('//', 1)[0].strip(' \t')
        cursor, had_letter = (0, False)
        for m in TAG_RE.finditer(text):
            segment = text[cursor:m.start()]
            if '＠' in segment:
                segment = segment.split('＠', 1)[0]
                if segment:
                    cursors[state]['rows'][-1] += segment
                    had_letter = True
                cursor = len(text)
                break
            if segment:
                cursors[state]['rows'][-1] += segment
                had_letter = True
            token = m.group()
            tag = re.match('</?([\\w]+)', token)[1]
            closing = token.startswith('</')
            attrs = dict(ATTR_RE.findall(token))
            if tag == 'pb':
                finish(f'pb:{line_no}')
                had_letter = False
            elif tag == 'monologue' and (not book):
                state = 'dialogue' if closing else 'monologue'
            elif tag == 'mobilephone':
                state = 'dialogue' if closing else 'mobilephone'
            elif tag == 'textboxtype':
                candidate = attrs.get('type')
                if candidate in ACTUAL_TYPES and (not (book and candidate != 'dialogue')):
                    state = 'book_dialogue' if book else candidate
                else:
                    ignored.append({'line': line_no, 'type': candidate, 'retained': state})
            elif tag == 'textbox' and attrs.get('visible', 'on') != 'off' and ('monologue' in state):
                state = 'dialogue'
            cursor = m.end()
        tail = text[cursor:].split('＠', 1)[0]
        if tail:
            cursors[state]['rows'][-1] += tail
            had_letter = True
        if had_letter:
            cursors[state]['rows'].append('')
    finish('eof')
    return (output, ignored)

def main():
    advances = {int(k): v for k, v in load(ROOT / 'build/font_advance_map.json').items()}
    inventory = load(ROOT / 'extract/textasset_inventory_by_id.json')
    ledger = load(ROOT / 'build/script_build_ledger.json')
    by_id = {r['path_id']: r for r in inventory}
    all_pages, regressions, original_overflows, ignored = ([], [], [], [])
    for row in ledger:
        original = Path(by_id[row['path_id']]['path']).read_bytes().decode('utf8')
        final = Path(row['path']).read_bytes()[2:].decode('utf-16-le')
        op, oi = audit(original, row['name'], advances)
        fp, fi = audit(final, row['name'], advances)
        assert [(p['page'], p['kind'], p['end'].split(':')[0]) for p in op] == [(p['page'], p['kind'], p['end'].split(':')[0]) for p in fp], row['path_id']
        for original_page, final_page in zip(op, fp):
            final_page = {'asset_id': row['path_id'], 'asset_name': row['name'], **final_page}
            all_pages.append(final_page)
            if final_page['overflow']:
                regressions.append({'original': original_page, 'final': final_page})
            if original_page['overflow']:
                original_overflows.append({'asset_id': row['path_id'], **original_page})
        ignored.extend(({'asset_id': row['path_id'], **x} for x in fi))
    save(ROOT / 'build/native_cumulative_pages.json', all_pages)
    save(ROOT / 'build/native_cumulative_overflows.json', regressions)
    save(ROOT / 'build/native_cumulative_original_overflows.json', original_overflows)
    save(ROOT / 'build/native_ignored_textbox_types.json', ignored)
    summary = {'scripts': len(ledger), 'pages': len(all_pages), 'overflow_pages': len(regressions), 'original_pages_over_current_envelope': len(original_overflows), 'ignored_types': ignored, 'ifdata_resources': [r['name'] for r in inventory if 'ifdata' in r['name'].lower()], 'native_wait_does_not_clear': True, 'runtime_tested': False}
    save(ROOT / 'build/native_cumulative_summary.json', summary)
    log(f'原生PB累计页高初检：{len(all_pages)}个文字框页，{len(regressions)}页需复核；wait不清页，忽略不存在的textboxtype按原生行为记录。')
    for row in regressions[:20]:
        p = row['final']
        print(p['asset_id'], p['page'], p['kind'], len(p['lines']), p['maxrows'], max(p['measured']), p['width'], p['lines'])
if __name__ == '__main__':
    main()
