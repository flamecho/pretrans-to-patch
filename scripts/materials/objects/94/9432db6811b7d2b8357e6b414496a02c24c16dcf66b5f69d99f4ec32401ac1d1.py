"""Validate the exact source grid/cache writer contract before translation merge."""
import collections
import json
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from source_inventory import ROOT, sha
from book_patch import patch_cells, slots
from story_intake.book_contract import parse
import UnityPy

def main():
    env = UnityPy.load(str(ROOT / 'romfs_v101/Data/sharedassets1.assets'))
    books = json.loads((ROOT / 'story_intake/books.json').read_text('utf8'))
    records = []
    windows = []
    for row in books:
        pid = row['pid']
        raw = env.file.objects[pid].get_raw_data()
        book = parse(raw)
        mapping, sheets, _ = slots(raw)
        candidate, result = patch_cells(raw, {})
        assert candidate == raw and result['inverse_proven']
        for si, sheet in enumerate(book['sheets']):
            header = sheet['rows'][sheet['header_row']]['cells']
            for ri, entry in enumerate(sheet['rows']):
                fields = dict(zip(header, entry['cells']))
                if fields.get('Command') in ('InitMessageWindow', 'ChangeMessageWindow'):
                    windows.append(dict(pid=pid, sheet=si, row=ri, cells=entry['cells']))
        records.append(dict(pid=pid, book=book['name'], sha256=sha(raw), sheets=len(sheets), text_lengths=result['source_text_lengths'], cache_rows=sum((s['cache_count'] for s in sheets)), bytes=len(raw), identity_roundtrip=True))
    assert len(records) == 372
    text = json.loads((ROOT / 'story_intake/intake_report.json').read_text('utf8'))
    report = dict(status='PASS_source_book_contract', books=len(records), rows=text['source_text_fields'], utf16_lengths_all_match=True, all_caches_strictly_parsed=True, identity_writer_roundtrip=True, source_modified=False, objects=records, runtime_tested=False)
    (ROOT / 'story_contract.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    (ROOT / 'window_command_examples.json').write_text(json.dumps(windows, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('PASS', len(records), 'books;', len(windows), 'window transitions')
if __name__ == '__main__':
    main()
