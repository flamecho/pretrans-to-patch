"""Extract the verified Japanese CSR scope of Spiral Memoria (Switch v0)."""
import argparse
import collections
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / '_lib'))
from spiral_csr import NAMES, clean_text, parse, verify_flow

EXPECTED = {'adv001.CSR'} | {f'adv{route}{chapter:02}.CSR' for route in range(1, 5) for chapter in range(1, 4)}
FINGERPRINTS = {
    'adv001.CSR': '9fc8e09204044b8519b6fb41fc08489c1a2107ffcd3b50772b4841c7efa1a6d4',
    'adv101.CSR': '26cde5dc2ff60de6aacc87ecf85c628171878b738ad93865863989ce8258ea20',
    'adv102.CSR': 'f8e72f4c6e68d448e10e43020568e49b036c16896fc6a5297fdd191e2731a6fa',
    'adv103.CSR': '9a3170c439184ac93dab8b3816977d5802972ec4f0a0778baadc7105701bb726',
    'adv201.CSR': '5b6776e6618357ef4a2e61f922df80c9fdf6d3391a57b8aae07aece48bcebd7e',
    'adv202.CSR': 'b4e21b513d54f6d412f600ce43f2bf547e3f624f7fddd49b27235eb08af6e80b',
    'adv203.CSR': '7805913634b666732c5210165b73aaefea3321fd1beafd0dcf5a64944ff00502',
    'adv301.CSR': 'bb90cd3da42c6d3be8afdf94ae0c696e20226773dc5546762ba677301aa3fcc5',
    'adv302.CSR': 'a8ba767666017ae4612334f1febbb7802f0fc037eee6d1e7b92c460866a26e13',
    'adv303.CSR': 'b377fd7f56120dddb19437b02f232f04d1de7b8477a5aed1084269c1079b2a56',
    'adv401.CSR': '8956a1ceefedd40cd9822eadc8d5f0a451e053ec37ecfa5735560167ca4b70d9',
    'adv402.CSR': '3dc0d4a67a80dada20e7cfb11298082fd3e5820f781c3c32969c49755d5dab2f',
    'adv403.CSR': '6a782564907a0807eca12adea74e4262b4cefd5f4e4989e6da11a20db3cc36bf',
}


def extract(resources, out, audit=None):
    sources = {p.name: p for p in (resources / 'csr').glob('*.CSR') if '_en' not in p.name}
    if set(sources) != EXPECTED:
        raise ValueError('unexpected Japanese script scope')
    rows = []
    counts = collections.Counter()
    files = {}
    for filename in sorted(sources):
        data = sources[filename].read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if digest != FINGERPRINTS[filename]:
            raise ValueError(f'{filename}: source differs from the verified build')
        records, labels = parse(data)
        flow = verify_flow(records)
        current = None
        file_counts = collections.Counter()
        for rec in records:
            op = tuple(rec['op'])
            counts['commands'] += 1
            if op == (6, 0):
                current = rec['name_id']
                if current not in NAMES:
                    raise ValueError('unverified visible name ID')
                counts['name_commands'] += 1
            elif op in {(6, 1), (6, 3)}:
                if current is None:
                    raise ValueError('message without name state')
                text = clean_text(rec['text'])
                if not text:
                    raise ValueError('empty body record')
                name = NAMES[current]
                quote = ('（', '）') if op == (6, 3) else ('「', '」')
                rendered = f'◆{name}◆{quote[0]}{text}{quote[1]}' if name else text
                rows.append({'line': len(rows) + 1, 'source': filename, 'offset': rec['offset'],
                             'kind': 'body', 'name_id': current, 'name': name, 'text': rendered,
                             'soft_breaks': rec['text'].count('\x01')})
                counts['body'] += 1
                counts['thought' if op == (6, 3) else 'normal_body'] += 1
                counts['named_body' if name else 'narration'] += 1
                file_counts['body'] += 1
            elif op == (4, 17):
                text = clean_text(rec['text'])
                if not text:
                    raise ValueError('empty displayed choice')
                rows.append({'line': len(rows) + 1, 'source': filename, 'offset': rec['offset'],
                             'kind': 'choice', 'text': text, 'target': rec['target']})
                counts['choices'] += 1
                file_counts['choices'] += 1
            elif op == (4, 16):
                # playSnr 0x4D24A4 reads the prompt and discards its return value.
                counts['undisplayed_selection_prompts'] += 1
            elif op == (4, 18):
                counts['choice_groups'] += 1
        counts['labels'] += len(labels)
        files[filename] = {'bytes': len(data), 'sha256': digest, 'commands': len(records),
                           'labels': len(labels), 'flow': flow, **file_counts}
    if (counts['body'], counts['thought'], counts['choices'], counts['choice_groups'], counts['labels']) != (8660, 701, 53, 24, 85):
        raise ValueError('record counts differ from verified build')
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(''.join(r['text'] + '\n' for r in rows), encoding='utf-8-sig', newline='\n')
    summary = {'counts': dict(counts), 'files': files, 'segment_rows': len(rows),
               'multi_segment_pages': 0, 'rows': len(rows), 'bytes': out.stat().st_size,
               'sha256': hashlib.sha256(out.read_bytes()).hexdigest(),
               'layout': 'single: new body buffer per message, one displayed choice per row',
               'unresolved': 0, 'unknown_commands': 0, 'unconsumed_bytes': 0}
    if audit:
        audit.mkdir(parents=True, exist_ok=True)
        (audit / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
        (audit / 'rows.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows), encoding='utf-8', newline='\n')
    print(json.dumps({k: v for k, v in summary.items() if k != 'files'}, ensure_ascii=False, indent=2))
    return summary


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--resources', required=True, type=Path)
    ap.add_argument('--out', required=True, type=Path)
    ap.add_argument('--audit', type=Path)
    args = ap.parse_args()
    extract(args.resources, args.out, args.audit)
