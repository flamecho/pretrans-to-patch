"""Extract all English story pages and actual choices from Byakko-tai US v0."""
import argparse
import collections
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE/'_lib'))
from byakkotai_csr import NAMES, clean_text, parse, render, verify_flow

EXPECTED = {f'adv{x}_en.CSR' for x in ('00', '10', '20', '31', '32', '33', '34', '35', '36', '38')}
FINGERPRINTS = {
    'adv00_en.CSR': '80a232d75efa7fd2a5e4927c588130a86f945b19f8f272ca854fe6b160fe8d32',
    'adv10_en.CSR': 'afc568f9900703e3051c59d52f50d8d6759b39e304b3c45fdf9750535c58f417',
    'adv20_en.CSR': 'd98e00a1ea00ec3449b9717ec11603daf20a39cf1a5d5b566c42ff830ba5d146',
    'adv31_en.CSR': '053593efdf17460ab1882ef8a68ad4611191f5910ebe3c26eaf3589ebee681bc',
    'adv32_en.CSR': '233fa35c2e7ca954c70a8aa28f5d64c8faa1c3575cff5df05dbed38f69bb2c84',
    'adv33_en.CSR': 'a2c5bedc16f7a4f58d6b4ba05fb62b0c269b6614a810c51a8eb4a32199bf06aa',
    'adv34_en.CSR': '8f881aafc95192ad4a8a5544a1e06b0044d870f6caccd598575bd52f943d4d94',
    'adv35_en.CSR': 'e0d7fcdc492c5f77ebb5bca8eaca141e9d8856a9e18fc48cb0e08de353f3c291',
    'adv36_en.CSR': 'f0d3fd99832a8870c63f70827830ecfde714aedfdf5d35759f3c20a9842ee843',
    'adv38_en.CSR': '310ce12e8e4a9b0c279463589bbe529f0377affaf1385b19a092d36d355e6991',
}


def extract(resources, out, audit=None):
    sources = {p.name:p for p in (resources/'csr').glob('*.CSR')}
    if set(sources) != EXPECTED:
        raise ValueError('unexpected English scenario scope')
    counts = collections.Counter()
    files = {}
    rows = []
    for filename in sorted(sources):
        data = sources[filename].read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if FINGERPRINTS and digest != FINGERPRINTS[filename]:
            raise ValueError(f'{filename}: differs from the verified source build')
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
                    raise ValueError(f'unverified English name ID {current}')
                counts['name_commands'] += 1
            elif op in {(6, 1), (6, 3)}:
                if current is None:
                    raise ValueError('body without name state')
                text = clean_text(rec['text'])
                if not text:
                    raise ValueError('empty body')
                rendered = render(text, current, thought=op==(6, 3))
                rows.append({'line':len(rows)+1, 'source':filename, 'offset':rec['offset'],
                             'kind':'body', 'name_id':current, 'name':NAMES[current],
                             'text':rendered, 'soft_breaks':rec['text'].count('\x01')})
                counts['body'] += 1
                counts['soft_breaks'] += rec['text'].count('\x01')
                counts['named_body' if NAMES[current] else 'narration'] += 1
                file_counts['body'] += 1
            elif op == (4, 17):
                text = clean_text(rec['text'])
                if not text:
                    raise ValueError('empty actual selection')
                rows.append({'line':len(rows)+1, 'source':filename, 'offset':rec['offset'],
                             'kind':'choice', 'text':text, 'target':rec['target']})
                counts['choices'] += 1
                file_counts['choices'] += 1
            elif op == (4, 16):
                # getTextEn(false) is consumed and discarded; no display assignment.
                counts['undisplayed_selection_prompts'] += 1
            elif op == (4, 18):
                counts['choice_groups'] += 1
            elif op == (6, 4):
                # engLf adjusts message counters; it neither reads a parameter nor clears NameText.
                counts['english_counter_commands'] += 1
        counts['labels'] += len(labels)
        files[filename] = {'bytes':len(data), 'sha256':digest, 'commands':len(records),
                           'labels':len(labels), 'flow':flow, **file_counts}
    if (counts['body'], counts['choices'], counts['choice_groups'], counts['labels']) != (8336, 45, 19, 110):
        raise ValueError('counts differ from verified Byakko-tai build')
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(''.join(r['text']+'\n' for r in rows), encoding='utf-8-sig', newline='\n')
    summary = {'counts':dict(counts), 'files':files, 'segment_rows':len(rows),
               'multi_segment_pages':0, 'rows':len(rows), 'bytes':out.stat().st_size,
               'sha256':hashlib.sha256(out.read_bytes()).hexdigest(),
               'layout':'single: each getTextEn call resets the message buffer; one choice per row',
               'unresolved':0, 'unknown_commands':0, 'unconsumed_bytes':0}
    if audit:
        audit.mkdir(parents=True, exist_ok=True)
        (audit/'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2)+'\n', encoding='utf-8', newline='\n')
        (audit/'rows.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False)+'\n' for r in rows), encoding='utf-8', newline='\n')
    print(json.dumps({k:v for k,v in summary.items() if k!='files'}, ensure_ascii=False, indent=2))
    return summary


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--resources', required=True, type=Path)
    ap.add_argument('--out', required=True, type=Path)
    ap.add_argument('--audit', type=Path)
    args = ap.parse_args()
    extract(args.resources, args.out, args.audit)
