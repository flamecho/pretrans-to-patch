# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract Japanese Vinculum Hearts dialogue and displayed choices from CSR1.00."""
from pathlib import Path
import argparse, collections, hashlib, json, sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / '_lib'))
from vinculum_csr import NAMES, clean_text, parse, verify_flow
EXPECTED = {'adv000.CSR', 'adv001.CSR'} | {f'adv{route}{chapter:02}.CSR' for route in range(1, 7) for chapter in range(2, 6)}

def extract(resources, out, audit=None, parsed=None):
    sources = {p.name: p for p in (resources / 'csr').glob('*.CSR') if '_en' not in p.name}
    if set(sources) != EXPECTED:
        raise ValueError('unexpected Japanese script scope')
    cache = json.loads(parsed.read_text(encoding='utf-8')) if parsed else None
    rows = []
    counts = collections.Counter()
    files = {}
    labels_total = 0
    for filename in sorted(sources):
        path = sources[filename]
        data = path.read_bytes()
        if cache:
            if cache['summary']['files'][filename]['sha256'] != hashlib.sha256(data).hexdigest():
                raise ValueError('parsed cache source changed')
            records = cache['records'][filename]
            labels = cache['labels'][filename]
        else:
            records, labels = parse(data)
        flow = verify_flow(records)
        labels_total += len(labels)
        current = None
        file_rows = []
        for rec in records:
            op = tuple(rec['op'])
            counts['commands'] += 1
            if op == (6, 0):
                current = rec['name_id']
                counts['name_commands'] += 1
                if current not in NAMES:
                    raise ValueError('unverified name ID')
            elif op in {(6, 1), (6, 3)}:
                if current is None:
                    raise ValueError('message has no name state')
                text = clean_text(rec['text'])
                if not text:
                    raise ValueError('unexpected empty message')
                name = NAMES[current]
                quote = ('（', '）') if op == (6, 3) else ('「', '」')
                rendered = f'◆{name}◆{quote[0]}{text}{quote[1]}' if name else text
                row = {'line': len(rows) + 1, 'source': filename, 'offset': rec['offset'], 'kind': 'body', 'name_id': current, 'name': name, 'text': rendered, 'soft_breaks': rec['text'].count('\x01')}
                rows.append(row)
                file_rows.append(row)
                counts['body'] += 1
                counts['named_body' if name else 'narration'] += 1
            elif op == (4, 17):
                text = clean_text(rec['text'])
                row = {'line': len(rows) + 1, 'source': filename, 'offset': rec['offset'], 'kind': 'choice', 'text': text, 'target': rec['target']}
                rows.append(row)
                file_rows.append(row)
                counts['choices'] += 1
            elif op == (4, 16):
                counts['undisplayed_selection_prompts'] += 1
            elif op == (4, 18):
                counts['choice_groups'] += 1
        files[filename] = {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(), 'commands': len(records), 'labels': len(labels), 'flow': flow, 'body': sum((r['kind'] == 'body' for r in file_rows)), 'choices': sum((r['kind'] == 'choice' for r in file_rows))}
    if (counts['body'], counts['choices'], counts['undisplayed_selection_prompts'], labels_total) != (11542, 115, 48, 201):
        raise ValueError('script records differ from the verified build')
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(''.join((r['text'] + '\n' for r in rows)), encoding='utf-8-sig', newline='\n')
    summary = {'counts': dict(counts), 'files': files, 'labels': labels_total, 'segment_rows': len(rows), 'multi_segment_pages': 0, 'rows': len(rows), 'bytes': out.stat().st_size, 'sha256': hashlib.sha256(out.read_bytes()).hexdigest(), 'format': 'UTF-8 BOM, LF, no empty rows', 'layout': 'single: one body command per message page; one choice per row'}
    if audit:
        audit.mkdir(parents=True, exist_ok=True)
        (audit / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
        (audit / 'rows.jsonl').write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in rows)), encoding='utf-8', newline='\n')
    print(json.dumps({k: v for k, v in summary.items() if k != 'files'}, ensure_ascii=False, indent=2))
    return summary
if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--resources', required=True, type=Path)
    ap.add_argument('--out', required=True, type=Path)
    ap.add_argument('--audit', type=Path)
    ap.add_argument('--parsed', type=Path)
    a = ap.parse_args()
    extract(a.resources, a.out, a.audit, a.parsed)
