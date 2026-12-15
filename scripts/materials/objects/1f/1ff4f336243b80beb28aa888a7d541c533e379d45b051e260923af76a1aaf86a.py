"""Read-only story inventory and conservative DB candidates; no final decisions."""
import _ptp_source_config_dd3699d310 as _ptp_config
from pathlib import Path
import collections, difflib, hashlib, json, re, sqlite3, struct, sys, zipfile
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT), str(HERE)]
from source_inventory import ROOT
from book_contract import parse
import UnityPy
DB = Path(_ptp_config.value('input_ab89837cf7'))
DATA = ROOT / 'romfs_v101/Data'
SPACE = re.compile('(?:\\\\r\\\\n|\\\\n|\\r\\n|\\n|[\\u3000\\t ])+')
STYLE = re.compile('<(?:/?(?:ruby|size|align|color|em|b|i|space|style)(?:=[^<>]+)?|#[0-9a-fA-F]+)>')
PARAM = re.compile('<param=([^<>]+)>')

def norm(s):
    return SPACE.sub('', STYLE.sub('', s))

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def js(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf8')

def jsonl(path, rows):
    path.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in rows)), encoding='utf8')

def literals():
    raw = (DATA / 'Managed/Metadata/global-metadata.dat').read_bytes()
    h = struct.unpack_from('<8I', raw)
    assert h[0] == 4205910959
    if h[1] == 39:
        off, size, count, start, length, n = h[2:]
        assert size == count * 4 and count == n + 1
        offsets = struct.unpack_from(f'<{count}I', raw, off)
        assert offsets[0] == 0 and offsets[-1] == length
        return [raw[start + a:start + b].decode('utf8') for a, b in zip(offsets, offsets[1:])]
    assert h[1] == 31
    off, size, start, length = h[2:6]
    assert size % 8 == 0
    out = []
    for p in range(off, off + size, 8):
        n, index = struct.unpack_from('<II', raw, p)
        assert index + n <= length
        out.append(raw[start + index:start + index + n].decode('utf8'))
    return out

def db():
    with zipfile.ZipFile(DB) as z:
        member, = [n for n in z.namelist() if n.lower().endswith('.sqlite')]
        try:
            raw = z.read(member)
        except RuntimeError:
            raw = z.read(member, pwd=__import__('os').environ.get('PRETRANS_ARCHIVE_PASSWORD', '').encode('utf-8') or None)
    conn = sqlite3.connect(':memory:')
    conn.deserialize(raw)
    tables = [x[0] for x in conn.execute("select name from sqlite_master where type='table'")]
    assert 'artificialtrans' in tables
    columns = [x[1] for x in conn.execute('pragma table_info(artificialtrans)')]
    origin = 'origin' if 'origin' in columns else "''"
    values = list(conn.execute(f"select id,source,json_extract(machineTrans,'$.rengong'),{origin} from artificialtrans order by id"))
    return (values, dict(path=str(DB), zip_sha256=sha(DB.read_bytes()), member=member, sqlite_sha256=sha(raw), rows=len(values), human_rows=sum((bool(x[2]) for x in values)), columns=columns))

def chapter_param_strings(raw):
    found = []
    for p in range(28, len(raw) - 8, 4):
        n = struct.unpack_from('<I', raw, p)[0]
        if not 1 <= n <= 200 or p + 4 + n > len(raw):
            continue
        try:
            s = raw[p + 4:p + 4 + n].decode('utf8')
        except UnicodeDecodeError:
            continue
        if s.startswith('default') or s in ('Name', 'name', 'familyName', 'FamilyName', '雛', '亜麻乃'):
            found.append(dict(offset=p, value=s))
    return found

def main():
    HERE.mkdir(exist_ok=True)
    story = []
    objects = []
    classes = collections.Counter()
    params = collections.Counter()
    mirrored = collections.Counter()
    cache_text = []
    chapter_defaults = []
    non_command_text = []
    files = [p for p in DATA.iterdir() if p.is_file() and (p.suffix == '.assets' or p.name.startswith('level'))]
    for path in files:
        env = UnityPy.load(str(path))
        for obj in env.objects:
            if obj.type.name != 'MonoBehaviour':
                continue
            head = obj.parse_monobehaviour_head()
            if not head.m_Script:
                continue
            cls = head.m_Script.deref_parse_as_object().m_ClassName
            classes[cls] += 1
            if cls == 'AdvChapterData':
                chapter_defaults.extend((dict(file=path.name, pid=obj.path_id, **r) for r in chapter_param_strings(obj.get_raw_data())))
            if cls != 'AdvImportBook':
                continue
            raw = obj.get_raw_data()
            book = parse(raw)
            counts = collections.Counter()
            for si, sheet in enumerate(book['sheets']):
                headers = sheet['rows'][sheet['header_row']]['cells']
                counts['cache_rows'] += len(sheet['cache'])
                for ci, cells in enumerate(sheet['cache']):
                    fields = dict(zip(headers, cells))
                    if fields.get('Text') or fields.get('Japanese'):
                        cache_text.append(dict(file=path.name, pid=obj.path_id, sheet=si, row=ci, fields=fields))
                for ri, row in enumerate(sheet['rows']):
                    if ri == sheet['header_row']:
                        continue
                    fields = dict(zip(headers, row['cells']))
                    text = fields.get('Text', '')
                    if not text or row['comment']:
                        continue
                    if 'Command' not in fields:
                        non_command_text.append(dict(file=path.name, pid=obj.path_id, sheet=si, row=ri, fields=fields))
                        continue
                    counts['visible_text_candidates'] += 1
                    source = dict(file=path.name, pid=obj.path_id, book=book['name'], sheet=si, row=ri, index=row['index'], cmd=fields.get('Command', ''), speaker=fields.get('Arg1', ''), window=fields.get('WindowType', ''), page=fields.get('PageCtrl', ''), source=text, language_cells={k: v for k, v in fields.items() if k in ('Japanese', 'English', 'Simplified characters', 'Traditional Chinese')})
                    story.append(source)
                    params.update(PARAM.findall(text))
                    if fields.get('Japanese') == text:
                        mirrored['Text_equals_Japanese'] += 1
                    else:
                        mirrored['Text_differs_Japanese'] += 1
            objects.append(dict(file=path.name, pid=obj.path_id, name=book['name'], bytes=len(raw), sha256=sha(raw), sheets=len(book['sheets']), decoded_to_eof=True, counts=counts))
        print(path.name, 'books', len(objects), 'text', len(story), flush=True)
    d, info = db()
    exact = collections.defaultdict(list)
    clean = collections.defaultdict(list)
    for rid, source, target, origin in d:
        if target:
            item = dict(id=rid, source=source, target=target, origin=origin)
            exact[source].append(item)
            clean[norm(source)].append(item)
    native = literals()
    native_names = [dict(id=i, source=s) for i, s in enumerate(native) if s in ('雛', '亜麻乃')]
    defaults = {}
    for name in params:
        if name.lower() == 'name':
            defaults[name] = '雛'
        elif name.lower() == 'familyname':
            defaults[name] = '亜麻乃'
    candidates = []
    unmatched = []
    ambiguous = []
    counts = collections.Counter()
    macro_issues = []
    for row in story:
        s = row['source']
        method = 'unmatched'
        matches = []
        if s in exact:
            method = 'exact'
            matches = exact[s]
        elif norm(s) in clean:
            method = 'whitespace_style_candidate'
            matches = clean[norm(s)]
        else:
            instantiated = PARAM.sub(lambda m: defaults.get(m[1], m[0]), s)
            if norm(instantiated) in clean:
                method = 'default_name_candidate'
                matches = clean[norm(instantiated)]
        counts[method] += 1
        out = {**row, 'status': 'candidate_only_not_applied', 'method': method, 'candidates': matches}
        if not matches:
            unmatched.append(out)
        elif len({m['target'] for m in matches}) > 1:
            ambiguous.append(out)
        if matches and PARAM.search(s):
            t = matches[0]['target']
            for name, n in collections.Counter(PARAM.findall(s)).items():
                default_cn = '雏' if name.lower() == 'name' else '亚麻乃'
                if t.count(default_cn) != n:
                    macro_issues.append(dict(file=row['file'], pid=row['pid'], sheet=row['sheet'], row=row['row'], source=s, target=t, macro=name, source_count=n, default_cn_count=t.count(default_cn)))
        candidates.append(out)
    for row in unmatched:
        needle = norm(PARAM.sub(lambda m: defaults.get(m[1], m[0]), row['source']))
        close = difflib.get_close_matches(needle, clean, n=4, cutoff=0.5)
        row['unapproved_near'] = [dict(score=difflib.SequenceMatcher(None, needle, k).ratio(), rows=clean[k]) for k in close]
    jsonl(HERE / 'story_raw.jsonl', story)
    jsonl(HERE / 'matching_candidates.jsonl', candidates)
    jsonl(HERE / 'unmatched.jsonl', unmatched)
    jsonl(HERE / 'ambiguous.jsonl', ambiguous)
    js(HERE / 'books.json', objects)
    js(HERE / 'cache_text_fields.json', cache_text)
    js(HERE / 'macro_review.json', macro_issues)
    js(HERE / 'default_name_evidence.json', dict(native_candidates=native_names, chapter_aligned_candidates=chapter_defaults, substitutions=defaults, note='Candidates only; native/default consumers owned by UI audit.'))
    js(HERE / 'non_command_text.json', non_command_text)
    report = dict(status='read_only_intake_no_patch_no_final_translation_ledger', serialized_files=[p.name for p in files], book_objects=len(objects), books_strictly_decoded_to_eof=len(objects), source_text_fields=len(story), commands=dict(collections.Counter((r['cmd'] for r in story))), explicit_break_fields=sum((bool(re.search('\\\\n|\\\\r\\\\n|\\r\\n|\\n', r['source'])) for r in story)), parameter_spellings=dict(params), matching_counts=dict(counts), ambiguous_fields=len(ambiguous), unmatched_fields=len(unmatched), macro_recovery_needing_review=len(macro_issues), mirrors=dict(mirrored), cache_text_fields=len(cache_text), translation_database=info, no_automatic_fuzzy_acceptance=True, runtime_tested=False, patch_built=False, source_raw_sha256=sha((HERE / 'story_raw.jsonl').read_bytes()))
    js(HERE / 'intake_report.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
