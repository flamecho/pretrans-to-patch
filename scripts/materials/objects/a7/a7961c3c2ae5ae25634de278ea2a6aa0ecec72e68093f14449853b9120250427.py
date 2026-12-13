# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Sinner's Choice: Lucifer PC multilingual PF8: Japanese display text only.

Static extraction. Source fingerprint, archive closure and complete AST grammar
are checked before output. Requires internal _lib/lua_literal.py.
"""
import argparse, hashlib, json, re, struct, sys
from pathlib import Path
from collections import Counter
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / '_lib'))
from lua_literal import T, parse
SOURCE_SHA = '74a5a962590c9e8070e52c99cfee50aad0cfe19f69f95cd1a73fcbeb95edeb64'

def sha(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda: f.read(4194304), b''):
            h.update(b)
    return h.hexdigest()

def write(p, t, enc='utf-8'):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('w', encoding=enc, newline='\n') as f:
        f.write(t)

def save(p, v):
    write(p, json.dumps(v, ensure_ascii=False, indent=2) + '\n')

def extract(path, output, audit):
    assert sha(path) == SOURCE_SHA, 'Unreviewed source build'
    f = path.open('rb')
    assert f.read(3) == b'pf8'
    idx, n = struct.unpack('<II', f.read(8))
    assert n == 7019
    es = []
    for _ in range(n):
        nl = struct.unpack('<I', f.read(4))[0]
        nm = f.read(nl).decode('utf-8')
        sep, off, size = struct.unpack('<III', f.read(12))
        assert sep == 0
        es.append((nm, off, size))
    at = f.tell()
    tail = f.read(7 + idx - at)
    assert len(tail) == 4 + n * 8 + 8 + 4
    assert struct.unpack_from('<I', tail)[0] == n + 1 and struct.unpack_from('<I', tail, len(tail) - 4)[0] == at - 7
    assert len({nm for nm, _, _ in es}) == n
    last = 7 + idx
    for nm, o, z in sorted(es, key=lambda e: e[1]):
        assert o == last
        last = o + z
    assert last == path.stat().st_size
    f.seek(7)
    key = hashlib.sha1(f.read(idx)).digest()
    by = {nm: (o, z) for nm, o, z in es}

    def read(nm):
        o, z = by[nm]
        f.seek(o)
        raw = f.read(z)
        assert len(raw) == z
        kk = (key * ((z + 19) // 20))[:z]
        return (int.from_bytes(raw, 'big') ^ int.from_bytes(kk, 'big')).to_bytes(z, 'big').decode('utf-8-sig')
    cfg = read('system\\table\\list_windows_ja.tbl')
    assert 'lastname = "審問官"' in cfg and 'favoritefood = "オムレツ"' in cfg
    defaults = {'lastname': '審問官', 'favoritefood': 'オムレツ'}
    asts = {Path(nm.replace('\\', '/')).name: parse(read(nm)) for nm, _, _ in es if nm.lower().endswith('.ast')}
    assert len(asts) == 56
    rows = []
    stats = Counter()
    names = Counter()
    tags = Counter()
    files = {}
    links = []
    expected_chars = Counter()
    maxrows = 0
    for fn, doc in sorted(asts.items()):
        assert doc['astver'] == 2.0 and doc['astname'] == 'ast'
        root = doc['ast']
        assert isinstance(root, T) and (not root.arr)
        isstory = bool(re.match('^\\d\\d', fn))
        cnt = Counter()
        for bid, b in root.map.items():
            if bid == 'label':
                continue
            assert isinstance(b, T)
            for cmd in b.arr:
                assert isinstance(cmd, T) and len(cmd.arr) == 1
                if cmd.arr[0] == 'excall':
                    dest = cmd.map.get('file', fn[:-4])
                    assert dest + '.ast' in asts
                    links.append((fn, bid, dest))
                if cmd.arr[0] == 'msg':
                    assert cmd.map.get('no') in (1, 2)
            tx = b.map.get('text')
            sl = b.map.get('select')
            if not isstory:
                assert tx is None and sl is None
            if tx is not None:
                assert isinstance(tx, T) and set(tx.map) <= set(('ja', 'en', 'cn', 'tw', 'vo'))
                pg = tx.map['ja']
                assert len(pg.arr) == 1 and (not pg.map)
                pg = pg.arr[0]
                assert isinstance(pg, T) and set(pg.map) <= {'name'}
                assert sum((c.arr[0] == 'text' for c in b.arr)) == 1
                name = ''
                nn = pg.map.get('name')
                if nn:
                    assert not nn.map and 1 <= len(nn.arr) <= 2 and all((isinstance(x, str) for x in nn.arr))
                    name = nn.arr[-1]
                    assert '{' not in name
                    names[name] += 1
                parts = []
                linecount = 0
                for v in pg.arr:
                    if isinstance(v, str):
                        parts.append(v)
                        expected_chars.update(v)
                    else:
                        assert isinstance(v, T) and len(v.arr) == 1
                        tag = v.arr[0]
                        tags[tag] += 1
                        if tag == 'rt2':
                            assert not v.map
                            linecount += 1
                        elif tag == 'exfont':
                            assert v.map in ({}, {'style': 'bold'})
                        elif tag == 'heroname':
                            assert set(v.map) == {'mode'}
                            s = defaults[v.map['mode']]
                            parts.append(s)
                            expected_chars.update(s)
                        else:
                            raise ValueError(('Unknown display token', fn, bid, tag))
                text = name + ''.join(parts)
                expected_chars.update(name)
                assert text.strip() and (not any((ord(c) < 32 for c in text)))
                assert linecount <= 3
                maxrows = max(maxrows, linecount)
                rows.append({'line': len(rows) + 1, 'source': fn, 'block': bid, 'kind': 'message', 'name': name, 'text': text})
                cnt['message'] += 1
            if sl is not None:
                assert set(sl.map) == {'ja', 'en', 'cn', 'tw'} and (not sl.arr)
                assert sum((c.arr[0] == 'select' and c.map.get('text') == 'select' for c in b.arr)) == len(sl.map['ja'].arr)
                for text in sl.map['ja'].arr:
                    assert isinstance(text, str) and text.strip()
                    expected_chars.update(text)
                    rows.append({'line': len(rows) + 1, 'source': fn, 'block': bid, 'kind': 'choice', 'text': text})
                    cnt['choice'] += 1
        files[fn] = dict(cnt)
        stats.update(cnt)
    assert stats == {'message': 8398, 'choice': 2} and sum((bool(v) for v in files.values())) == 35
    assert tags == {'rt2': 12074, 'exfont': 136, 'heroname': 29}
    assert Counter(''.join((r['text'] for r in rows))) == expected_chars
    write(output, '\n'.join((r['text'] for r in rows)) + '\n', 'utf-8-sig')
    summary = {'source_sha256': SOURCE_SHA, 'archive_members': n, 'asts': len(asts), 'narrative_scripts': 35, 'wrappers_without_text': 21, 'stats': dict(stats), 'tokens': dict(tags), 'defaults': defaults, 'names': dict(names), 'max_source_lines': maxrows, 'files': files, 'rows': len(rows), 'sha256': sha(output), 'unresolved': 0}
    save(audit / 'summary.json', summary)
    save(audit / 'rows.json', rows)
    save(audit / 'links.json', links)
    print(json.dumps({k: v for k, v in summary.items() if k not in ('names', 'files')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('pfs', type=Path)
    ap.add_argument('output', type=Path)
    ap.add_argument('--audit-dir', type=Path, required=True)
    a = ap.parse_args()
    extract(a.pfs, a.output, a.audit_dir)
