# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract the verified Palais de Royale PC script and narrative text resources."""

class _PretransRequiredProfile:
    """Lazy caller-owned literal/JSON profile; no file access during import."""

    def __init__(self, variable):
        self.variable = variable
        self.value = None

    def _load(self):
        if self.value is None:
            import os, json, ast
            path = os.environ.get(self.variable)
            if not path:
                raise ValueError('Provide caller-owned profile path in ' + self.variable)
            with open(path, 'r', encoding='utf-8') as handle:
                text = handle.read()
            self.value = json.loads(text) if path.lower().endswith('.json') else ast.literal_eval(text)
        return self.value

    def __getitem__(self, key):
        return self._load()[key]

    def __iter__(self):
        return iter(self._load())

    def __len__(self):
        return len(self._load())

    def __contains__(self, key):
        return key in self._load()

    def get(self, *args):
        return self._load().get(*args)

    def items(self):
        return self._load().items()

    def keys(self):
        return self._load().keys()

    def values(self):
        return self._load().values()
from pathlib import Path
from collections import Counter
import argparse, csv, io, json, hashlib, re, posixpath
from ayanomiya_extract import archive_index, archive_members
from _lib.kogado_royale import NativeScript
DEBUG_NOTES = {160590, 160715, 3177569, 3220970, 3221100, 3222691, 3222782, 3222908, 3223441}
UI_NOTES = {2951873, 2951955, 3195052, 3211321, 3214374, 3214472, 3214572, 3214754, 3214922, 3215241, 3217045, 3217336, 3217443, 3217503}
DUMMY_PAYLOADS = _PretransRequiredProfile('PRETRANS_PROFILE_DD6649F3C325')
PROFILE_HELP = {'ken/txt/fun/pri/pri%04d.txt' % i for i in range(33, 39)}

def wrap(speaker, body):
    if not speaker.strip():
        return body
    if not body.lstrip(' \t\u3000').startswith(('「', '『', '（', '(')):
        body = '「' + body + '」'
    return speaker + body

def exclusion(item):
    rva = int(item['rva'], 16)
    if 76667 <= rva < 134184:
        return 'tutorial'
    if rva in DEBUG_NOTES:
        return 'debug-status'
    if rva in UI_NOTES:
        return 'system-operation'
    if rva in {160248, 3202379}:
        return 'standalone-name-list'
    bodies = [''.join(v[1]) for v in item['variants']]
    if bodies and all((b in DUMMY_PAYLOADS for b in bodies)):
        return 'dummy-script'
    if bodies and all((b.startswith('『ｗａｌｌｐａｐｅｒ』フォルダの中に') and b.endswith('の壁紙が作成されました！') for b in bodies)):
        return 'wallpaper-notification'
    if item['kind'] == 'shared-choice-table':
        return 'shared-choice-table'
    if bodies and (not any((b.strip() for b in bodies))):
        return 'empty-text'
    return None

def native_rows(script, calls):
    rows = []
    ledger = []
    counts = Counter()
    dynamic = []
    for source in calls:
        item = dict(source, source='kenscr.dll', output_lines=[])
        reason = exclusion(item)
        if not reason:
            reason = item['kind']
            if item['rva'] == '0x2f4560':
                assert {tuple(v[1]) for v in item['variants']} == {('（特に呼ぶ人は居ないわね）', '（やっぱり考え直す）'), ('（その名を告げる）', '（やっぱり考え直す）')}
                item['variants'] = [('', ('（特に呼ぶ人は居ないわね）', '（その名を告げる）', '（やっぱり考え直す）'))]
            if item['rva'] == '0x30ddb2':
                assert '以上の%c名。' in {''.join(v[1]) for v in item['variants']}
            for speaker, parts in item['variants']:
                if item['kind'] in {'choice', 'choice-table'}:
                    values = [p for p in parts if p.strip()]
                else:
                    body = ''.join(parts).replace('\r', '').replace('\n', '')
                    values = [wrap(speaker, body)] if body.strip() else []
                for text in values:
                    assert text.strip() and (not any((c in text for c in '\r\n\t'))), (item['rva'], text)
                    assert not re.search('[\\uE000-\\uF8FF\\uFFFD]', text), (item['rva'], text)
                    rows.append(text)
                    item['output_lines'].append(len(rows))
                    if '%' in text:
                        assert re.sub('%[sc]', '', text).find('%') < 0, (item['rva'], text)
                        dynamic.append(dict(line=len(rows), rva=item['rva'], text=text))
        counts[reason] += 1
        item['disposition'] = reason
        ledger.append(item)
    return (rows, ledger, counts, dynamic)

def resource_rows(root, script):
    archive = root / 'graphics.arc'
    with archive.open('rb') as stream:
        assert hashlib.file_digest(stream, 'sha256').hexdigest() == 'fcf7c1338fe597133db8e89d5c6db10631c84a8cf4595dd73d28f379a30ccc9f', 'Unverified resource build'
    index = archive_index(archive)
    selected = {x['name'] for x in index if x['name'].endswith(('.txt', '.ctl'))}
    members = {n: b.decode('utf-16') if b.startswith(b'\xff\xfe') else b.decode('cp932') for n, b, info in archive_members(archive, selected)}
    assert len(index) == 5510 and len(members) == 1494, (len(index), len(members))
    txt = {n: s for n, s in members.items() if n.endswith('.txt')}
    cat = {n: s for n, s in members.items() if n.endswith('.ctl')}

    def entries(name):
        data = cat[name].split('#DATA', 1)[1]
        for fields in csv.reader(io.StringIO(data)):
            if len(fields) >= 4 and fields[0].strip().isdigit() and fields[1].strip() and fields[3].strip():
                path = posixpath.normpath(posixpath.join(posixpath.dirname(name), fields[3].strip()))
                assert path in txt, (name, fields, path)
                yield (fields[1], path)
    rows = []
    ledger = []
    consumed = set()
    counts = Counter()

    def add(category, title, path, override=None):
        assert path not in consumed, path
        consumed.add(path)
        text = txt[path] if override is None else override
        body = ''.join(text.splitlines())
        assert body.strip() and (not re.search('[\\uE000-\\uF8FF\\uFFFD]', body)), (path, body)
        rows.append('【' + title + '】' + body)
        ledger.append(dict(source='graphics.arc', member=path, disposition=category, output_lines=[len(rows)]))
        counts[category] += 1
    names = {}
    for title, path in entries('ken/ctl/uni.ctl'):
        unit = int(path.rsplit('uni', 1)[1][:-4])
        names[unit] = title
        add('character-introduction', title, path)
    assert len(names) == 35
    for name in sorted(cat):
        if not re.fullmatch('ken/ctl/pri\\d\\d\\.ctl', name):
            continue
        owner = names[int(name[-6:-4])]
        for title, path in entries(name):
            if path in PROFILE_HELP:
                consumed.add(path)
                ledger.append(dict(source='graphics.arc', member=path, disposition='profile-gameplay-help', output_lines=[]))
                counts['profile-gameplay-help'] += 1
            else:
                add('character-secret', owner + '／' + title, path)
    for title, path in entries('ken/ctl/wal.ctl'):
        if path.endswith('/wal15.txt'):
            consumed.add(path)
            ledger.append(dict(source='graphics.arc', member=path, disposition='divination-help', output_lines=[]))
            counts['divination-help'] += 1
        elif path.endswith('/wal16.txt'):
            lines = txt[path].splitlines()
            assert lines == ['代々の王がまつりごとを行った、', '仕事用の大きな部屋。', '現在の情勢を確認したり、政務の', '委任を行うことが出来ます。']
            add('location-description', title, path, ''.join(lines[:2]))
            ledger[-1]['excluded_tail'] = ''.join(lines[2:])
        else:
            add('location-description', title, path)
    for title, path in entries('ken/ctl/pre.ctl'):
        add('gift-description', title, path)
    for path in sorted(txt):
        if '/fur/' not in path:
            continue
        if not txt[path].strip():
            continue
        item = int(path.rsplit('fur', 1)[1][:-4])
        title = script.item_name(item)
        assert title.strip() and 'ダミー' not in title, (path, title)
        add('furniture-description', title, path)
    for path, text in txt.items():
        if path in consumed:
            continue
        group = 'empty-resource' if not text.strip() else 'system-or-unreferenced-resource'
        assert '/pri/' not in path or not text.strip(), path
        counts[group] += 1
        ledger.append(dict(source='graphics.arc', member=path, disposition=group, output_lines=[]))
    assert len(ledger) == len(txt) == 1449, (len(ledger), len(txt))
    return (rows, ledger, counts, dict(archive_members=len(index), text_members=len(txt), catalogues=len(cat)))

def extract(root, audit=None):
    script = NativeScript(root / 'kenscr.dll')
    calls = script.calls()
    rows, ledger, counts, dynamic = native_rows(script, calls)
    native_count = len(rows)
    extra, resources, rcounts, rstats = resource_rows(root, script)
    for item in resources:
        item['output_lines'] = [native_count + i for i in item['output_lines']]
    rows.extend(extra)
    ledger.extend(resources)
    assert len(rows) == native_count + len(extra)
    stats = dict(native_calls=len(calls), native_rows=native_count, resource_rows=len(extra), rows=len(rows), native_counts=dict(counts), resource_counts=dict(rcounts), text_rows=sum((len(x['output_lines']) for x in ledger if x['source'] == 'kenscr.dll' and x['kind'] in {'text', 'note'})), choice_rows=sum((len(x['output_lines']) for x in ledger if x['source'] == 'kenscr.dll' and x['kind'] in {'choice', 'choice-table'})), dynamic_rows=len(dynamic), dynamic_calls=len({x['rva'] for x in dynamic}), multiple_click_pages=0, unresolved_decoding=0, instructions=len(script.INS), code_tables=len(script.code_tables), **rstats)
    if audit:
        audit.mkdir(parents=True, exist_ok=True)
        for name, data in [('source_map.json', ledger), ('dynamic.json', dynamic), ('summary.json', stats), ('formats.json', script.formats)]:
            (audit / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    return (rows, stats)

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('root', type=Path, help='KENROY directory or the containing game directory')
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--audit', type=Path, help='Optional temporary source ledger and counts')
    ap.add_argument('--dynamic', choices=['templates'], default='templates', help='Keep source runtime placeholders')
    args = ap.parse_args()
    root = args.root
    if not (root / 'kenscr.dll').is_file():
        root = root / 'ROYAL/KENROY'
    rows, stats = extract(root, args.audit)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text('\n'.join(rows) + '\n', encoding='utf-8-sig', newline='\n')
    print(json.dumps(stats, ensure_ascii=False))
    print('SHA256', hashlib.sha256(args.out.read_bytes()).hexdigest())
if __name__ == '__main__':
    main()
