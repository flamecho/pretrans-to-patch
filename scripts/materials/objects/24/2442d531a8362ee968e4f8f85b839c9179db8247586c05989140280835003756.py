"""Selector-checked script/cache writeback. All native identity stays in place."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
from continue_native_v011 import *
from extract_project import invocation, strip_comments, SCRIPT_CALL, REWORD_CALL, unquote
from metadata_writer_v011 import EXTRA
from PIL import ImageFont
DELTA = BUILD11 / 'text_delta'
REPORT_ROOT = BUILD11
RUBY = re.compile('#([^#]*?)#\\[([^]]*)\\]')
SOFT = re.compile('\\\\\u3000?')
FONT = ImageFont.truetype(_ptp_config.value('input_54da9c4d81'), 45)
MAXWIDTH = 1150.0

def flat(t):
    return SOFT.sub('', t)

def remove_markup(t):
    """Obtain plain translated wording for measurement and wrapping."""
    t = RUBY.sub('\\1', t)
    return re.sub('\\$([^$]*)\\$', '\\1', t)

def width(t):
    t = RUBY.sub('\\1', t)
    t = re.sub('\\$([^$]*)\\$', '\\1', t)
    t = t.replace('&', '国国国国国')
    return FONT.getlength(t) - max(0, len(t) - 1) * 45 * 0.028

def wrap(t):
    assert '\\' not in t and '\n' not in t, repr(t)
    if width(t) <= MAXWIDTH:
        return t
    chunks = re.findall('.*?[。！？；，、：](?:[」』】）]*)|.+$', t)
    out = []
    cur = ''
    for chunk in chunks:
        if width(cur + chunk) <= MAXWIDTH:
            cur += chunk
            continue
        if cur:
            out.append(cur)
            cur = ''
        if width(chunk) > MAXWIDTH:
            out.append(chunk)
        else:
            cur = chunk
    if cur:
        out.append(cur)
    result = '\\'.join(out)
    assert flat(result) == t
    return result

def prepare_text(selector, t):
    return wrap(remove_markup(t))

def replace_literal(line, old, new):
    if not old.startswith('"'):
        old = '"' + old + '"'
    assert old.startswith('"') and old.endswith('"') and ('"' not in new), (repr(old), repr(new))
    assert line.count(old) == 1, (line, old)
    return line.replace(old, '"' + new + '"', 1)

def main():
    rows = [json.loads(x) for x in (BUILD11 / 'translation_frozen_v012.jsonl').read_text(encoding='utf-8').splitlines()]
    source_rows = {(r['record_selector']['script'], r['record_selector']['source_line']): r for r in rows if r['kind'] in ('dialogue', 'novel_segment')}
    namecounts = json.loads((BUILD11 / 'speaker_translations.json').read_text(encoding='utf-8'))
    names = {k: max(v, key=v.get) for k, v in namecounts.items()}
    names['修道院長'] = '修道院长'
    names['近藤+宗助'] = '近藤+宗助'
    rewords = json.loads((BUILD11 / 'reword_analysis.json').read_text(encoding='utf-8'))
    translated = []
    for start in (0, 100, 200, 300):
        translated.extend((BUILD11 / f'reword_zh_{start:03}.txt').read_text(encoding='utf-8').splitlines())
    assert len(rewords) == len(translated) == 408
    rw = {(r['script'], r['line']): (r, t) for r, t in zip(rewords, translated)}
    edits = []
    pending = []
    macro_exceptions = []
    markup_pending = []
    for path in sorted((SOURCE / 'Data/StreamingAssets/Script').glob('*.h')):
        raw = path.read_bytes()
        source = raw.decode('utf-8-sig')
        lines = source.splitlines(keepends=True)
        changed = False
        for n, line in enumerate(lines, 1):
            key = (path.stem, n)
            r = source_rows.get(key)
            if r:
                text = remove_markup(r['projected_body'])
                speaker = r['projected_speaker']
                assert '\n' not in text
                if r['source_text'].count('&') != text.count('&'):
                    assert r.get('explicit_macro_exception'), key
                    macro_exceptions.append(key)
                original = r['source_literal']
                if ('#' in r['source_text'] or '$' in r['source_text']) and text != r['projected_body']:
                    markup_pending.append({'selector': key, 'source': r['source_text'], 'translation': text, 'policy': 'removed'})
                result = prepare_text(key, text)
                if key == ('EV406-003', 894):
                    token = '"' + unquote(original)
                    assert line.count(token) == 1 and line.rstrip().endswith(token)
                    replacement = line.replace(token, '"' + result)
                else:
                    replacement = replace_literal(line, original, result)
                if speaker is not None and r['source_speaker'] and (speaker != r['source_speaker']):
                    replacement = replace_literal(replacement, '"' + r['source_speaker'] + '"', names.get(r['source_speaker'], speaker))
                lines[n - 1] = replacement
                changed = True
                edits.append({'script': path.stem, 'line': n, 'body': result, 'speaker': speaker, 'kind': r['kind']})
                if any((width(t) > MAXWIDTH for t in result.split('\\'))) or len(result.split('\\')) > 3:
                    pending.append({'selector': key, 'kind': r['kind'], 'text': result, 'widths': [round(width(t), 2) for t in result.split('\\')]})
            elif key in rw:
                r, text = rw[key]
                args = r['args']
                assert unquote(args[-1]).count('&') == text.count('&'), key
                result = prepare_text(key, text)
                replacement = replace_literal(line, args[-1], result)
                oldname = unquote(args[-3])
                newname = names.get(oldname, oldname)
                if oldname != newname:
                    replacement = replace_literal(replacement, args[-3], newname)
                lines[n - 1] = replacement
                changed = True
                edits.append({'script': path.stem, 'line': n, 'body': result, 'kind': 'reword'})
        if changed:
            output = ('\ufeff' if raw.startswith(b'\xef\xbb\xbf') else '') + ''.join(lines)
            out = DELTA / 'Data/StreamingAssets/Script' / path.name
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(output.encode('utf-8'))
    assert len([r for r in edits if r['kind'] != 'reword']) == 29254
    assert len([r for r in edits if r['kind'] == 'reword']) == 408
    mapping = json.loads((BUILD11 / 'cache_map.json').read_text(encoding='utf-8'))
    editmap = {(r['script'], r['line']): r['body'] for r in edits}
    member = 'Data/StreamingAssets/aa/Switch/scenario_talk_data_assets_all_7eb73348761fca7a6925c5a271dbcf16.bundle'
    env = UnityPy.load(str(SOURCE / member))
    expected = {}
    bypath = collections.defaultdict(list)
    for r in mapping:
        bypath[r['path_id']].append(r)
    for obj in env.objects:
        if obj.path_id not in bypath:
            continue
        tr = obj.read_typetree()
        before = copy.deepcopy(tr)
        for r in bypath[obj.path_id]:
            entry = tr['dataList'][r['cache_index']]
            assert entry['text'] == r['cache_text']
            entry['text'] = editmap[r['script'], r['line']]
        obj.save_typetree(tr)
        expected[obj.path_id] = tr
    packed = env.file.save(packer='original')
    out = DELTA / member
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(packed)
    parsed = UnityPy.load(packed)
    original = UnityPy.load(str(SOURCE / member))
    old = stable_objects(original)
    new = stable_objects(parsed)
    assert old.keys() == new.keys()
    for key, o in new.items():
        if key[1] in expected:
            assert o.read_typetree() == expected[key[1]]
        else:
            assert o.get_raw_data() == old[key].get_raw_data()
    save_json(REPORT_ROOT / 'script_edit_manifest.json', edits)
    save_json(REPORT_ROOT / 'layout_pending.json', pending)
    save_json(REPORT_ROOT / 'markup_pending.json', markup_pending)
    save_json(REPORT_ROOT / 'script_writer_verification.json', {'native_records': 29254, 'reword_records': 408, 'cache_records': len(mapping), 'cache_objects': len(expected), 'ruby_policy': 'remove ruby only; dictionary restoration handled by current stage', 'cache_readback_passed': True, 'macro_exceptions': macro_exceptions, 'layout_pending': len(pending), 'markup_pending': len(markup_pending), 'release_ready': False})
    print('Script/cache candidate written', len(edits), 'layout pending', len(pending), 'markup', len(markup_pending), flush=True)
    for r in pending[:12]:
        print(r)
if __name__ == '__main__':
    main()
