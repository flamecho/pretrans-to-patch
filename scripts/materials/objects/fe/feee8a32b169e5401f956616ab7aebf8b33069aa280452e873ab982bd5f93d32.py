"""Read physical LTE script lines; accumulate rows across wait until true clears.

This is a conservative static audit, not an execution of the game's branches.
It tracks each lexical block independently and reports any unexpected transition.
"""
import argparse
import json
from collections import Counter
from pathlib import Path
from project import WORK, save, log, sha
from extract_visible_records import TAG, ATTR, trim_comment, parse
LIMITS = {'dialogue': 3, 'memory_dialogue': 2, 'monologue': 15, 'memory_monologue': 12, 'mobilephone': 10, 'ifdatetitle': 4, 'book_dialogue': 13}
MEASURES = {'dialogue': (14, 610, 682, 270, 426), 'memory_dialogue': (16, 610, 682, 270, 460), 'monologue': (12, 555, 701, 206, 66), 'memory_monologue': (12, 555, 701, 206, 66), 'mobilephone': (13, 276, 322, 342, 191), 'ifdatetitle': (16, 354, 384, 33, 69), 'book_dialogue': (14, 555, 753, 207, 67)}

def audit_script(row, path):
    raw = Path(path).read_text('utf8')
    fields = parse({**row, 'path': str(path)})
    ranges = [(s['start'], s['end'], r['id']) for r in fields if r['role'] == 'body' for s in r['spans']]
    spans = iter(ranges)
    active = next(spans, None)
    kind = 'book_dialogue' if row['name'].startswith('book_') else 'dialogue'
    rows = 0
    page = []
    pages = []
    offset = 0
    pending_clear = False

    def finish(reason):
        nonlocal rows, page
        if page:
            pages.append({'path_id': row['path_id'], 'script': row['name'], 'kind': kind, 'rows': rows, 'maxrows': LIMITS.get(kind, 3), 'end': reason, 'visible_lines': list(page)})
        rows = 0
        page = []
    for line_no, physical in enumerate(raw.splitlines(keepends=True), 1):
        line = trim_comment(physical.rstrip('\r\n')).strip(' \t')
        if not line or line.startswith(('＠', '@')):
            offset += len(physical)
            continue
        cursor = 0
        visible = ''
        ids = []
        tokens = list(TAG.finditer(line))
        for tag in tokens + [None]:
            end = tag.start() if tag else len(line)
            text = line[cursor:end]
            if text:
                if pending_clear:
                    finish('deferred_pb_clear')
                    pending_clear = False
                visible += text
                pos = offset + cursor
                while active and active[1] <= pos:
                    active = next(spans, None)
                if active and active[0] <= pos < active[1] and (active[2] not in ids):
                    ids.append(active[2])
            if tag is None:
                break
            name = tag[1].lower()
            closing = tag[0].startswith('</')
            attrs = {a[1]: a[2] for a in ATTR.finditer(tag[0])}
            reset = False
            new_kind = kind
            if name == 'pb':
                if visible:
                    rows += 1
                    page.append({'line': line_no, 'text': visible, 'records': ids})
                    visible = ''
                    ids = []
                finish('pb')
                pending_clear = True
            elif name == 'block':
                if page:
                    finish('block_with_residual')
                pending_clear = False
            elif name == 'monologue':
                reset = True
                new_kind = 'dialogue' if closing else 'monologue'
            elif name == 'mobilephone':
                reset = True
                new_kind = 'dialogue' if closing else 'mobilephone'
            elif name == 'mobilephoneend':
                reset = True
                new_kind = 'dialogue'
            elif name == 'textboxtype':
                reset = True
                new_kind = attrs.get('type', kind)
            elif name == 'moshistart':
                reset = True
                new_kind = 'ifdatetitle'
            elif name == 'moshititle' and closing:
                reset = True
                new_kind = 'dialogue'
            elif name == 'clear' and attrs.get('target') in ('all', 'textbox'):
                reset = True
            if reset:
                if visible:
                    rows += 1
                    page.append({'line': line_no, 'text': visible, 'records': ids})
                    visible = ''
                    ids = []
                finish(name)
                kind = new_kind
                pending_clear = False
            cursor = tag.end()
        if visible:
            rows += 1
            page.append({'line': line_no, 'text': visible, 'records': ids})
        offset += len(physical)
    finish('eof')
    return pages

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', action='store_true')
    args = parser.parse_args()
    inventory = json.loads((WORK / 'textasset_inventory.json').read_text('utf8'))
    ledger_path = WORK / 'script_build_ledger.json'
    if args.source:
        expected = {r['path_id'] for r in json.loads((WORK / 'script_translation_frozen.json').read_text('utf8'))}
    else:
        expected = {r['path_id'] for r in json.loads(ledger_path.read_text('utf8'))}
    pages = []
    for row in inventory:
        if row['path_id'] not in expected:
            continue
        path = Path(row['path']) if args.source else WORK / 'scripts_translated_by_id' / f"{row['path_id']}.txt"
        pages.extend(audit_script(row, path))
    overflow = [p for p in pages if p['rows'] > p['maxrows']]
    residual = [p for p in pages if p['end'] == 'block_with_residual']
    advances = {int(k): v for k, v in json.loads((WORK / 'font_advance_map.json').read_text('utf8')).items()}
    width_issues = []
    preferred_margin_exceptions = []
    height_issues = []
    for p in pages:
        size, preferred, physical, x, y = MEASURES.get(p['kind'], MEASURES['dialogue'])
        for line in p['visible_lines']:
            expanded = line['text'].replace('%name%', '千' * 5).replace('%family%', '千' * 5)
            measured = sum((advances.get(ord(c), 24) for c in expanded)) * size * 16 / 220
            line['measured_width'] = measured
            if measured > physical + 0.001:
                width_issues.append({'path_id': p['path_id'], 'kind': p['kind'], 'physical_bound': physical, **line})
            elif measured > preferred + 0.001:
                preferred_margin_exceptions.append({'path_id': p['path_id'], 'kind': p['kind'], 'preferred_bound': preferred, 'physical_bound': physical, **line})
        pitch = 44 * 0.1 * (size * 16 / 22) * 0.8
        bottom = y + max(0, p['rows'] - 1) * pitch + 36 * size * 16 / 220
        p['conservative_bottom'] = bottom
        if bottom > 544 + 0.001:
            height_issues.append({'path_id': p['path_id'], 'script': p['script'], 'kind': p['kind'], 'rows': p['rows'], 'bottom': bottom})
    prefix = 'body_native_source' if args.source else 'body_native_final'
    save(WORK / f'{prefix}_pages.json', pages)
    save(WORK / f'{prefix}_overflow.json', overflow)
    save(WORK / f'{prefix}_residual.json', residual)
    save(WORK / f'{prefix}_width_issues.json', width_issues)
    save(WORK / f'{prefix}_margin_exceptions.json', preferred_margin_exceptions)
    summary = {'pages': len(pages), 'overflow': len(overflow), 'residual_block_transitions': len(residual), 'kinds': dict(Counter((p['kind'] for p in pages))), 'physical_width_issues': len(width_issues), 'preferred_margin_exceptions': len(preferred_margin_exceptions), 'screen_height_issues': len(height_issues), 'height_issues': height_issues, 'wait_does_not_clear': True, 'fullwidth_space_rows_counted': True, 'runtime_tested': False, 'limitation': 'Lexical block audit; not branch execution.'}
    save(WORK / f'{prefix}_summary.json', summary)
    if not args.source:
        summary['source_script_build_ledger_sha256'] = sha(ledger_path)
        summary['script_layout_plan_sha256'] = sha(WORK / 'script_layout_plan.json')
        summary['row_geometry'] = {k: {'size': v[0], 'preferred_width': v[1], 'physical_width_bound': v[2], 'anchor': [v[3], v[4]], 'maxrows': LIMITS[k]} for k, v in MEASURES.items()}
        save(WORK / 'script_native_page_audit.json', summary)
    log(f"物理行累计审计({('源日文' if args.source else '最终中文')})：{len(pages)}页，{len(overflow)}页超过保守容量，{len(residual)}处带残留文字的block转入待核对；wait保持累计，全角空格空行计入高度。")
    print(json.dumps(summary, ensure_ascii=False))
if __name__ == '__main__':
    main()
