"""Read-only display inventory with original literal spans retained."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ff35f8a523 as _ptp_config
import sys, json, re, sqlite3, collections, hashlib
from pathlib import Path
W = Path(__file__).resolve().parent
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, _ptp_config.value('input_aada1d608e'))
import srxrev_extract as e
LONG = re.compile('\\[(=*)\\[')
IDENT = re.compile('[A-Za-z_]\\w*')

def tokenize(text):
    i = 0
    while i < len(text):
        if text[i].isspace():
            i += 1
            continue
        if text.startswith('--', i):
            m = LONG.match(text, i + 2)
            if m:
                at = text.find(']' + m[1] + ']', m.end())
                assert at >= 0
                i = at + len(m[1]) + 2
            else:
                at = text.find('\n', i)
                i = len(text) if at < 0 else at
            continue
        m = LONG.match(text, i)
        if m:
            at = text.find(']' + m[1] + ']', m.end())
            assert at >= 0
            stop = at + len(m[1]) + 2
            v = text[m.end():at]
            if v.startswith('\r\n'):
                v = v[2:]
            elif v.startswith(('\r', '\n')):
                v = v[1:]
            yield dict(kind='str', value=v, start=i, end=stop, long=True)
            i = stop
            continue
        if text[i] in '"\'':
            value, end = e.parse_string(text, i)
            yield dict(kind='str', value=value, start=i, end=end, long=False)
            i = end
            continue
        m = IDENT.match(text, i)
        if m:
            yield dict(kind='id', value=m[0], start=i, end=m.end())
            i = m.end()
            continue
        yield dict(kind='char', value=text[i], start=i, end=i + 1)
        i += 1

def call_strings(tokens):
    names = {'Msg', 'stMsg', 'MsgSelect', 'MsgName', 'SysDlg', 'FontPrint', 'FontPrintCreateBuffer', 'Print', 'PrintCreateBuffer'}
    for i, t in enumerate(tokens):
        if t['kind'] != 'id' or t['value'] not in names or i + 1 >= len(tokens) or (tokens[i + 1]['value'] != '('):
            continue
        if i and tokens[i - 1]['value'] == 'function':
            continue
        depth = 0
        arg = 0
        found = []
        for u in tokens[i + 2:]:
            v = u['value']
            if u['kind'] == 'char':
                if v in '({[':
                    depth += 1
                elif v in ')}]':
                    if v == ')' and depth == 0:
                        break
                    depth -= 1
                elif v == ',' and depth == 0:
                    arg += 1
            if u['kind'] == 'str' and depth == 0:
                found.append(dict(**u, arg=arg))
        for u in found:
            yield (t, u)

def canonical(s):
    return re.sub('[\\s\\u3000]+', '', s)

def main():
    dbpath = next((W / 'database').glob('*.sqlite'))
    db = sqlite3.connect('file:' + dbpath.as_posix() + '?mode=ro', uri=True)
    donors = []
    exact = collections.defaultdict(list)
    norm = collections.defaultdict(list)
    for ident, source, machine, origin in db.execute('select id,source,machineTrans,origin from artificialtrans'):
        tr = json.loads(machine).get('rengong')
        if not isinstance(tr, str) or not tr:
            continue
        r = dict(id=ident, source=source, translation=tr)
        donors.append(r)
        exact[source].append(r)
        norm[canonical(source)].append(r)
    db.close()
    records = []
    literals = []
    stats = collections.Counter()
    unmatched = []
    chars = set()
    for p in sorted((W / 'source/script').rglob('*.lua')):
        raw = p.read_bytes()
        try:
            text = raw.decode('utf-8-sig', errors='strict')
            encoding = 'utf-8-sig'
        except UnicodeDecodeError:
            assert p.name == 'easing.lua'
            text = raw.decode('cp932', errors='strict')
            encoding = 'cp932'
        ts = list(tokenize(text))
        relative = p.relative_to(W / 'source').as_posix()
        used = set()
        for c, s in call_strings(ts):
            name = c['value']
            arg = s['arg']
            mainfield = name == 'Msg' and arg == 1 or (name == 'stMsg' and arg == 2) or name == 'MsgSelect'
            category = 'dialogue' if name in ('Msg', 'stMsg') else 'choice' if name == 'MsgSelect' else 'name' if name == 'MsgName' or (name == 'stMsg' and arg == 1) else 'system'
            if not mainfield and (not (category == 'name' or name in ('SysDlg', 'FontPrint', 'FontPrintCreateBuffer', 'Print', 'PrintCreateBuffer'))):
                continue
            value = s['value']
            if name == 'stMsg':
                value = value.replace('_r', '\n')
            flattened = e.apply_macros(e.clean_block(value))
            if not flattened:
                continue
            rec = dict(member=relative, line=text.count('\n', 0, s['start']) + 1, call=name, category=category, literal_start=s['start'], literal_end=s['end'], source_literal=s['value'], display_source=flattened, original_macros=re.findall('@Vs\\d+|@K|@I|主人公名前', s['value']), long_string=s['long'], encoding=encoding)
            used.add(s['start'])
            candidates = exact.get(flattened, [])
            method = 'exact'
            if not candidates:
                candidates = norm.get(canonical(flattened), [])
                method = 'whitespace-normalized'
            translations = {x['translation'] for x in candidates}
            if len(translations) == 1:
                rec.update(translation=next(iter(translations)), database_ids=[x['id'] for x in candidates], match=method)
                chars.update(rec['translation'])
                stats[category + '_matched'] += 1
            elif candidates:
                rec.update(match='ambiguous', candidates=candidates)
                stats[category + '_ambiguous'] += 1
            else:
                rec['match'] = 'missing'
                stats[category + '_missing'] += 1
            records.append(rec)
            if mainfield and rec['match'] in ('missing', 'ambiguous'):
                unmatched.append(rec)
        for t in ts:
            if t['kind'] == 'str' and re.search('[\\u3041-\\u3096\\u30a1-\\u30fa\\u3400-\\u9fff]', t['value']):
                literals.append(dict(member=relative, line=text.count('\n', 0, t['start']) + 1, start=t['start'], end=t['end'], value=t['value'], direct_call_inventory=t['start'] in used))
    for row in donors:
        chars.update(row['translation'])
    nativechars = {c for row in literals for c in row['value'] if c.isprintable()}
    glyphs = sorted((c for c in chars | nativechars if c.isprintable()))
    for leaf, obj in (('display_inventory.json', records), ('japanese_literals.json', literals), ('unmatched_dialogue.json', unmatched)):
        (W / leaf).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (W / 'required_characters_preflight.txt').write_text(''.join(glyphs), encoding='utf-8')
    result = dict(stats=dict(stats), display_call_strings=len(records), japanese_literals=len(literals), undirect_japanese_literals=sum((not x['direct_call_inventory'] for x in literals)), required_preflight_characters=len(glyphs), source_files=433, note='Calls with variable text/table-driven UI need separate dataflow review. Macro-bearing donor translations are candidates only; original macros and controls must be reconstructed losslessly before use.')
    (W / 'text_inventory_summary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False))
    print('UNMATCHED_FIRST', json.dumps(unmatched[:8], ensure_ascii=False))
if __name__ == '__main__':
    main()
