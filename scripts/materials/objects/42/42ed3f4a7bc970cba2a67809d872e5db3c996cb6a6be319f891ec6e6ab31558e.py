# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Source-gated Ikekan Pro Godot 4.3/Dialogic Japanese narrative extraction.

Requires GDRE Tools CLI (static resource recovery, never starts the game) and
internal godot_translation.py. The --work directory is temporary and must be
recycled after independent verification. Output has BOM and LF.
"""
import argparse, ast, hashlib, json, re, struct, subprocess, sys
from pathlib import Path
from collections import Counter
sys.path.insert(0, str(Path(__file__).resolve().parent / '_lib'))
from godot_translation import Translation
SOURCE = 'de5a3f10a272c646b096b880f3b4f2f38718d5aa7d8e3a63f737c86f8c0a2e72'

def sha(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda: f.read(4194304), b''):
            h.update(b)
    return h.hexdigest()

def write(p, s, enc='utf-8'):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('w', encoding=enc, newline='\n') as f:
        f.write(s)

def save(p, v):
    write(p, json.dumps(v, ensure_ascii=False, indent=2) + '\n')

def invoke(args, log):
    p = subprocess.run([str(x) for x in args], stdin=subprocess.DEVNULL, capture_output=True, timeout=600)
    write(log, (p.stdout + p.stderr).decode('utf-8-sig', errors='replace'))
    assert p.returncode == 0, (log, p.returncode)

def recover(game, gdre, work):
    assert sha(game) == SOURCE, 'Unreviewed source'
    work.mkdir(parents=True, exist_ok=True)
    root = work / 'recovered'
    tables = work / 'translations_tres'
    assert not root.exists() and (not tables.exists()), 'Use a new temporary work directory'
    args = [gdre, '--headless', '--recover=' + str(game), '--output=' + str(root)] + ['--include=' + g for g in ('*.gdc', '*.translation', '*.scn', '*.res', 'project.binary', '*.dtl', '*.dch', '*.json', '*.csv', '*.import')]
    invoke(args, work / 'recovery.log')
    assert len(list(root.rglob('*.gd'))) == 363
    files = list(root.rglob('*.ja.translation'))
    assert len(files) == 66
    invoke([gdre, '--headless'] + ['--bin-to-txt=' + str(p) for p in files] + ['--output=' + str(tables)], work / 'translations.log')
    return (root, tables)

def extract(root, tables, output, audit):
    trs = {p.name: Translation(p.read_text(encoding='utf-8-sig')) for p in tables.glob('*.translation')}
    assert len(trs) == 66
    cfg = (root / 'project.godot').read_text(encoding='utf-8-sig')
    defaults = {n: re.search('^"' + n + '": "([^"\\n]+)"', cfg, re.M)[1] for n in ('avatar_first_name', 'player_fname', 'avatar_family_name')}
    assert defaults == {'avatar_first_name': '由仁', 'player_fname': '七橋', 'avatar_family_name': '七橋'}
    assert 'translation/original_locale="ja"' in cfg and 'translation/enabled=true' in cfg
    ct = trs['dialogic_character_translations.ja.translation']
    characters = {}
    for p in (root / 'dialogic_resources/chara_definitions').glob('*.dch'):
        s = p.read_text(encoding='utf-8')
        tid = re.search('"_translation_id": "([^"]+)"', s)[1]
        value = ct.get('Character/' + tid + '/name')
        assert value is not None
        original = json.loads(re.search('"display_name": ("(?:[^"\\\\]|\\\\.)*")', s)[1])
        assert value == original
        assert re.search('"prefix": ""', s) and re.search('"suffix": ""', s)
        characters[p.stem] = value
        ct.get('Character/' + tid + '/nicknames')
    rows = []
    stats = Counter()
    ids = set()
    chats = []
    files = {}
    sourcechars = Counter()
    methods = Counter()
    font_sizes = Counter()
    vcounts = Counter()

    def clean(s):

        def var(m):
            vcounts[m[1]] += 1
            return defaults[m[1]]
        s = re.sub('\\{([^}]+)\\}', var, s)

        def ft(m):
            font_sizes[m[1]] += 1
            return ''
        s = re.sub('\\[font_size="(45|12|20)"\\]', ft, s).replace('[/font_size]', '')
        assert not re.search('[\\[\\]{}\\\\\\x00-\\x1f\\ufffd\\ue000-\\uf8ff]', s), s
        return s

    def emit(s, fn, line, kind, tid='', speaker=''):
        s = clean(s)
        assert s.strip()
        sourcechars.update(s)
        rows.append({'line': len(rows) + 1, 'source': fn, 'source_line': line, 'id': tid, 'kind': kind, 'speaker': speaker, 'text': s})
        stats[kind] += 1

    def order(p):
        return (0 if p.stem == '1stbigbang' else 1 if p.stem == '2ndbigbang' else 3 if '/pro/' in p.as_posix() else 2, p.as_posix())
    timelines = sorted(root.rglob('*.dtl'), key=order)
    assert len(timelines) == 65
    for p in timelines:
        fn = p.relative_to(root).as_posix()
        tr = trs.get('dialogic_' + p.stem + '_translation.ja.translation')
        count = len(rows)
        local = []
        lines = p.read_text(encoding='utf-8-sig').splitlines()
        pending_locale = None
        for j, raw in enumerate(lines, 1):
            s = raw.strip()
            if not s or s.startswith('#'):
                continue
            if s.startswith(('if {locale}', 'elif {locale}')):
                pending_locale = s
            elif s == 'else:' and pending_locale:
                pending_locale = 'else'
            elif raw and (not raw[0].isspace()) and (not s.startswith(('if ', 'elif ', 'else:'))):
                pending_locale = None
            if s.startswith('do '):
                m = re.match('do (\\w+\\.\\w+)\\((.*)\\)$', s)
                assert m, (fn, j, s)
                meth, args = m.groups()
                methods[meth] += 1
                if meth == 'WidgetPlayer.show_caption':
                    if pending_locale == 'else':
                        text = ast.literal_eval('(' + args + ',)')[0]
                        emit(text, fn, j, 'caption')
                    continue
                if meth in ('WidgetPlayer.chat_init', 'WidgetPlayer.chat_msg'):
                    c = json.loads(ast.literal_eval(args), strict=False)
                    for msg in c.get('messages', []) if meth.endswith('chat_init') else [c]:
                        text = msg['main_text'].replace('\n', '').replace('\\n', '')
                        chats.append({'source': fn, 'source_line': j, 'text': text, 'match': None})
                continue
            if '#id:' in s:
                original, tid = s.rsplit('#id:', 1)
                tid = tid.strip()
                original = original.rstrip()
                assert tid not in ids
                ids.add(tid)
                if original.startswith(('label ', 'jump ')):
                    stats['label_jump_ids'] += 1
                    continue
                assert tr is not None
                if original.startswith('- '):
                    kind = 'Choice'
                    speaker = ''
                    name = ''
                    assert tr.get('Choice/' + tid + '/disabled_text', '') == ''
                else:
                    kind = 'Text'
                    m = re.fullmatch('(?:(\\w+)(?: \\([^)]*\\))?: )?(.*)', original)
                    assert m, (fn, j, original)
                    speaker = m[1] or ''
                    assert not speaker or speaker in characters, (fn, j, speaker)
                    name = characters.get(speaker, '')
                text = tr.get(f'{kind}/{tid}/text')
                assert text is not None
                assert '[n' not in text and '\n' not in text and ('\r' not in text), 'Unreviewed internal click or physical continuation'
                emit(name + text, fn, j, 'message' if kind == 'Text' else 'choice', tid, speaker)
                local.append({'line': j, 'text': text, 'id': tid})
            else:
                assert re.match('^(?:set |if |elif |else|jump |label |join |leave |update |audio |end|\\[(?:style|background|clear|wait|voice)\\b)', s), (fn, j, s)
        for chat in chats:
            if chat['source'] != fn:
                continue
            hit = next((r for r in local if chat['source_line'] < r['line'] < chat['source_line'] + 25 and r['text'] == chat['text']), None)
            if hit is None:
                hit = next((r for r in local if chat['source_line'] < r['line'] < chat['source_line'] + 25 and r['text'] in ('『' + chat['text'] + '』', '『' + chat['text'] + '』…と')), None)
            assert hit, (fn, chat)
            chat['match'] = hit['id']
        files[fn] = len(rows) - count
    assert stats['message'] == 3325 and stats['choice'] == 73 and (stats['caption'] == 3) and (stats['label_jump_ids'] == 150)
    assert len(chats) == 18 and len(ids) == 3548 and (len(characters) == 51)
    assert font_sizes == {'45': 1, '12': 1, '20': 1}
    assert all((not v for n, t in trs.items() if n != 'extra_ui.ja.translation' for k, v in t.entries.items() if k not in t.used)), 'Uncovered nonempty translation'
    assert all((chat['match'] for chat in chats))
    assert Counter(''.join((r['text'] for r in rows))) == sourcechars
    write(output, '\n'.join((r['text'] for r in rows)) + '\n', 'utf-8-sig')
    summary = {'source_sha256': SOURCE, 'timelines': len(timelines), 'characters': len(characters), 'ja_tables': len(trs), 'stats': dict(stats), 'files': files, 'default_variables': defaults, 'variables_expanded': dict(vcounts), 'font_sizes': dict(font_sizes), 'chat_sources_covered': len(chats), 'rows': len(rows), 'sha256': sha(output), 'unresolved': 0}
    save(audit / 'summary.json', summary)
    save(audit / 'rows.json', rows)
    save(audit / 'chat_sources.json', chats)
    print(json.dumps({k: v for k, v in summary.items() if k != 'files'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('game', type=Path)
    ap.add_argument('output', type=Path)
    ap.add_argument('--gdre', type=Path, required=True)
    ap.add_argument('--work', type=Path, required=True)
    a = ap.parse_args()
    r, t = recover(a.game, a.gdre, a.work)
    extract(r, t, a.output, a.work / 'audit')
