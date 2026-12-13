"""Create a review ledger: donor wording, ordered names, native style spans."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import re
WORK = Path(__file__).resolve().parent
AUDIT = WORK / 'text_audit'
MACRO = re.compile('\\[(firstname|familyname)\\]', re.I)
STYLE = re.compile('(\\[f size="\\d+"\\])(.*?)(\\[/f\\])', re.S)
PUNCT = re.compile('^[\\s「」『』（）()！？!?。、，,．.；;：:…―—～~っ]*$')

def flat(text):
    return text.replace('[br]', '').replace('\r', '').replace('\n', '').strip()

def main():
    rows = [json.loads(s) for s in (AUDIT / 'display_records.jsonl').read_text(encoding='utf-8').splitlines()]
    manual = []
    out = []
    summary = Counter()
    for row in rows:
        target = row['translation_candidate']
        if row['id'] == '059:00239:00008857':
            target = '「我怎么可能只让她坐这种连～～～都会逃走的车。万一出事，我会舍身保护你的，爱丽丝」'
            row['wording_correction'] = 'Source 彼女 must not become an extra fixed protagonist name'
        if row['id'] == '078:00060:0000239F':
            target = '「为什么在这种遍地都是石头的地方，自行车还能跑得起来啊！？」'
            row['wording_correction'] = 'Contextual clause order restores native emphasis to 自転車が走れる rather than the place clause'
        if row['macro_sequence']:
            observed = []

            def restore(match):
                key = 'firstname' if match.group() == '爱丽丝' else 'familyname'
                observed.append(key)
                return '[' + key + ']'
            target = re.sub('爱丽丝|利德尔', restore, target)
            assert observed == [s.lower() for s in row['macro_sequence']], (row['id'], observed, row['macro_sequence'])
            summary['ordered_name_restorations'] += 1
        assert not MACRO.findall(target) or MACRO.findall(target) == row['macro_sequence']
        row['target_wording'] = target
        row['target_wording_sha256'] = hashlib.sha256(target.encode('utf-8')).hexdigest()
        row['wording_provenance'] = 'provided_sqlite.rengong + ordered_macro_restoration'
        raw = flat(row['body_raw'])
        styles = list(STYLE.finditer(raw))
        if styles:
            tags = [tag for m in styles for tag in (m[1], m[3])]
            row['original_style_tags'] = tags
            if len(styles) == 1:
                m = styles[0]
                prefix, inside, suffix = (raw[:m.start()], m[2], raw[m.end():])
                if PUNCT.fullmatch(prefix) and PUNCT.fullmatch(suffix) and target.startswith(prefix) and target.endswith(suffix):
                    end = len(target) - len(suffix) if suffix else len(target)
                    styled = target[:len(prefix)] + m[1] + target[len(prefix):end] + m[3] + target[end:]
                    row['target_styled'] = styled
                    row['style_mapping'] = 'exact punctuation boundary anchors'
                    summary['structural_style_mapping'] += 1
                else:
                    manual.append({'id': row['id'], 'source': row['source'], 'target': target, 'native_spans': [m[2] for m in styles], 'source_raw': raw})
            else:
                manual.append({'id': row['id'], 'source': row['source'], 'target': target, 'native_spans': [m[2] for m in styles], 'source_raw': raw})
        else:
            row['target_styled'] = target
        out.append(row)
    (AUDIT / 'wording_prepared.jsonl').write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in out)), encoding='utf-8')
    (AUDIT / 'style_manual_review.json').write_text(json.dumps(manual, ensure_ascii=False, indent=2), encoding='utf-8')
    (AUDIT / 'style_manual_review.txt').write_text('\n'.join((f"{i:03d} {r['id']} JP={r['source_raw']}\n    ZH={r['target']}\n    STYLE={r['native_spans']}" for i, r in enumerate(manual))), encoding='utf-8')
    summary['manual_style_records'] = len(manual)
    print(dict(summary))
if __name__ == '__main__':
    main()
