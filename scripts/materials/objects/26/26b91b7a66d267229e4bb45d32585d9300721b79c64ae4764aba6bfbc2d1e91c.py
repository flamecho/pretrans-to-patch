"""Reconstruct translated fields, keeping native identity and dynamic names."""
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
from collections import Counter
import json, re
from supplements import SYSTEM, NAMES, LABELS
from recap_supplements import RECAP
ROOT = Path(__file__).parent
RUBY = re.compile('｛[^｛｝／]*／([^｛｝]*)｝')

def normal(s):
    return re.sub('\\s+', '', RUBY.sub('\\1', s))

def chapter(s):
    s = normal(s)
    m = re.fullmatch('(～(?:第[一二三四五六七八九十]+章|序章|終章)～)(.*)', s)
    if not m:
        return None
    return m[1].replace('終章', '终章') + LABELS[m[2]]

def dump(p, o):
    (ROOT / p).write_text(json.dumps(o, ensure_ascii=False, indent=2) + '\n', 'utf-8')
VARIANT_PREFIXES = _ptp_config.value('variant_prefixes_2e1b9f28c6')
CORRECTIONS = _ptp_config.value('corrections_33b49af25b')

def main():
    inv = json.loads((ROOT / 'text-match-inventory.json').read_text('utf-8'))
    ledger = []
    problems = []
    prefix = Counter()
    macros = []
    literal = []
    for r in inv:
        s = r['source']
        op = r['op']
        t = None
        provenance = None
        if not s:
            continue
        if op == 76:
            t = NAMES[s]
            provenance = 'direct-model:nameplate'
        elif op in (77, 78):
            if r['match']:
                t = r['match']['translation']
                provenance = f"sqlite:rengong:{r['match']['id']}"
                if op == 77 and r['lookup'] != s:
                    name = r['lookup'][:-len(s)]
                    translated = NAMES[name].replace('$n', '彩雪')
                    if t.startswith(translated):
                        t = t[len(translated):]
                        prefix[translated] += 1
                    else:
                        before, sep, after = t.partition('「')
                        if before.rstrip('：:') in VARIANT_PREFIXES.get(translated, set()) and sep:
                            prefix[before] += 1
                            t = sep + after
                        else:
                            problems.append(dict(r, reason='speaker-prefix', expected=translated))
                    if t.startswith(('：', '：')):
                        t = t[1:]
                if op == 77 and '$n' in s:
                    need = s.count('$n')
                    if t.count('彩雪') != need:
                        problems.append(dict(r, reason='dynamic-name-count', target=t))
                    else:
                        t = t.replace('彩雪', '$n')
                        macros.append(dict(file=r['file'], field=r['field'], source=s, translation=t))
                elif '彩雪' in t and (r['file'], r['field']) not in CORRECTIONS:
                    literal.append(dict(file=r['file'], field=r['field'], source=s, translation=t))
                if (r['file'], r['field']) in CORRECTIONS:
                    t = CORRECTIONS[r['file'], r['field']]
                    provenance += ';direct-model:pronoun-correction'
            elif s in SYSTEM:
                t = SYSTEM[s]
                provenance = 'direct-model:system'
            else:
                problems.append(dict(r, reason='missing-display-translation'))
        elif op == 70:
            if s in SYSTEM:
                t = SYSTEM[s]
                provenance = 'direct-model:system'
            elif (t := chapter(s)) is not None:
                provenance = 'direct-model:chapter'
            elif s == '？？？？？':
                t = s
                provenance = 'unchanged:unknown-chapter'
            else:
                continue
        if t is not None:
            assert not RUBY.search(t), (r['file'], r['field'], t)
            assert t.count('$n') == s.count('$n'), (r['file'], r['field'], s, t)
            ledger.append(dict(file=r['file'], field=r['field'], op=op, source=s, translation=t, provenance=provenance))
    recaps = json.loads((ROOT / 'recap-groups.json').read_text('utf-8'))
    for r in recaps:
        if r['match']:
            r['translation'] = r['match']['translation']
            r['provenance'] = f"sqlite:rengong:{r['match']['id']}"
        else:
            r['translation'] = RECAP[r['id']]
            r['provenance'] = 'direct-model:recap:2026-12-02'
    dump('translation-ledger.json', ledger)
    dump('translation-problems.json', problems)
    dump('recap-translations.json', recaps)
    dump('dynamic-name-review.json', macros)
    dump('literal-default-name-review.json', literal)
    print('LEDGER', len(ledger), 'BY_OP', Counter((r['op'] for r in ledger)), 'PREFIXES', prefix)
    print('PROBLEMS', len(problems), Counter((r['reason'] for r in problems)))
    for r in problems[:40]:
        print(r['reason'], r['file'], r['field'], repr(r['source']), repr(r.get('target') or r.get('match')))
    print('RECAPS', len(recaps), 'SUPPLEMENTS', sum((not r['match'] for r in recaps)), 'DYNAMIC', len(macros), 'LITERAL_NAMES', len(literal))
if __name__ == '__main__':
    main()
