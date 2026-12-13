# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Star's Lover PC: ASGARD UTF-16 ARC / rotated WS2, verified 2019 build.

Run on the ISO-extracted directory containing Rio.arc, Rio1.arc, Script.arc.
Never execute the game. Default surname/given name are sourced from this
build's LegacyGame.lua reset-name callback (lines 9985-9997).
"""
import argparse, hashlib, json, re, struct
from collections import Counter
from pathlib import Path
TEXT = re.compile(b'\\x14(.{4})char\\x00([^\\x00]*)\\x00', re.S)
NAME = re.compile(b'\\x15(%LF[^\\x00]*|)\\x00\\x00')
CLEAR = re.compile(b'\\x14(.{4})\\x00%P\\x00', re.S)
DEFAULTS = {'<@FAMNAME>': '花坂', '<@FIRNAME>': '愛莉'}
GLYPHS = {'\ue63e': '♥', '\ue641': '👍'}

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def write(p, text, encoding='utf-8'):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('w', encoding=encoding, newline='\n') as f:
        f.write(text)

def save(p, obj):
    write(p, json.dumps(obj, ensure_ascii=False, indent=2) + '\n')

def arc(path):
    d = Path(path).read_bytes()
    count, tablelen, size0, zero = struct.unpack_from('<4I', d)
    assert zero == 0 and 0 < count < 10000
    p = 16
    names = []
    pairs = []
    for i in range(count):
        start = p
        while d[p:p + 2] != b'\x00\x00':
            p += 2
            assert p + 2 <= len(d)
        names.append(d[start:p].decode('utf-16le'))
        p += 2
        if i < count - 1:
            pairs.append(struct.unpack_from('<II', d, p))
            p += 8
    assert p == tablelen + 8 and len(set(names)) == len(names)
    sizes = [size0] + [a for a, b in pairs]
    ends = [b for a, b in pairs]
    assert sum(sizes) == len(d) - p
    assert ends == [sum(sizes[:i + 1]) for i in range(count - 1)]
    out = {}
    for name, size in zip(names, sizes):
        b = d[p:p + size]
        p += size
        if name.lower().endswith('.ws2'):
            b = b.translate(bytes(((v << 6 | v >> 2) & 255 for v in range(256))))
        out[name] = b
    assert p == len(d)
    return out

def choices(b, files):
    out = []
    for m in re.finditer(b'\\x0f([\\x02-\\x08])', b):
        n = m[1][0]
        q = m.end()
        items = []
        try:
            for _ in range(n):
                cid = int.from_bytes(b[q:q + 2], 'little')
                q += 2
                e = b.index(0, q)
                text = b[q:e].decode('cp932')
                q = e + 1
                assert text and all((ord(c) >= 32 for c in text))
                assert b[q] == 0 and b[q + 2:q + 4] == b'\x00\x07'
                q += 4
                e = b.index(0, q)
                target = b[q:e].decode('cp932')
                q = e + 1
                assert target + '.ws2' in files
                items.append((cid, text, target))
        except (ValueError, UnicodeError, AssertionError, IndexError):
            continue
        out.append((m.start(), q, items))
    return out

def clean(text):
    text = re.sub('\\{([^{}:]+):[^{}]*\\}', lambda m: m[1], text)
    text = re.sub('\\\\n[ \\u3000]*', '', text)
    text = re.sub('%XS72|%XE|%K|%P', '', text)
    for key, val in DEFAULTS.items():
        text = text.replace(key, val)
    for key, val in GLYPHS.items():
        text = text.replace(key, val)
    assert not re.search('<@|%[A-Z]|\\\\[A-Za-z]|[\\x00-\\x1f\\ufffd]', text), text
    return text

def extract(root, output, audit):
    files = {}
    origins = {}
    counts = Counter()
    hashes = {}
    for an in ('Rio.arc', 'Rio1.arc', 'Script.arc'):
        ap = root / an
        hashes[an] = sha(ap)
        part = arc(ap)
        counts['archive_members'] += len(part)
        for n, b in part.items():
            assert n not in files
            files[n] = b
            origins[n] = an
    assert sum((n.endswith('.ws2') for n in files)) == 366
    assert files['LegacyGame.lua'][:5] == b'\x1bLuaS'
    assert '花坂'.encode('cp932') in files['LegacyGame.lua'] and '愛莉'.encode('cp932') in files['LegacyGame.lua']
    rows = []
    stats = Counter()
    ids = 0
    namecounts = Counter()
    rawchars = Counter()
    mappedchars = Counter()
    for n, b in files.items():
        if not n.endswith('.ws2'):
            continue
        stats['scripts'] += 1
        tt = list(TEXT.finditer(b))
        cc = choices(b, files)
        cl = list(CLEAR.finditer(b))
        namebyend = {m.end(): m[1].decode('cp932') for m in NAME.finditer(b)}
        entries = [(m.start(), 'text', m) for m in tt] + [(off, 'choice', items) for off, end, items in cc]
        seq = [int.from_bytes(m[1], 'little') for m in tt + cl] + [cid for off, end, items in cc for cid, t, tgt in items]
        assert sorted(seq) == list(range(len(seq))), (n, seq)
        stats['clear_records'] += len(cl)
        ids += len(seq)
        if entries:
            assert origins[n] == 'Rio1.arc', n
            stats['story_scripts'] += 1
        for off, kind, payload in sorted(entries, key=lambda x: x[0]):
            if kind == 'choice':
                stats['choice_groups'] += 1
                for cid, text, target in payload:
                    out = clean(text)
                    rows.append({'line': len(rows) + 1, 'kind': 'choice', 'source': n, 'offset': off, 'id': cid, 'text': out, 'target': target})
                    stats['choices'] += 1
            else:
                m = payload
                cid = int.from_bytes(m[1], 'little')
                text = m[2].decode('cp932')
                assert text.count('%K') == 1 and (text.endswith('%K%P') or text.endswith('%K'))
                if not text.endswith('%K%P'):
                    nxt = next((t.start() for t in tt if t.start() > off), len(b))
                    assert any((m.end() <= a < nxt for a, end, items in cc)), (n, off)
                    stats['choice_prompt_without_P'] += 1
                assert m.start() in namebyend, (n, off)
                rawname = namebyend[m.start()]
                assert not rawname or rawname.startswith('%LF')
                name = clean(rawname[3:]) if rawname else ''
                text = clean(text)
                assert text
                rawchars.update(m[2].decode('cp932'))
                mappedchars.update(text)
                if name:
                    assert text[0] in '「『（(' or text[-1] in '」』）)' or text == '👍', (n, off, name, text)
                out = name + text
                namecounts[name] += 1
                rows.append({'line': len(rows) + 1, 'kind': 'message', 'source': n, 'offset': off, 'id': cid, 'name': name, 'text': out})
                stats['messages'] += 1
    assert stats['messages'] == 12220 and stats['choices'] == 210 and (stats['choice_prompt_without_P'] == 71)
    assert len(rows) == stats['messages'] + stats['choices']
    write(output, '\n'.join((r['text'] for r in rows)) + '\n', 'utf-8-sig')
    summary = {'archive_hashes': hashes, 'members': dict(counts), 'stats': dict(stats), 'message_and_choice_ids': ids, 'names': dict(namecounts), 'defaults': DEFAULTS, 'rows': len(rows), 'output_sha256': sha(output), 'unresolved': 0}
    if audit:
        save(audit / 'summary.json', summary)
        save(audit / 'rows.json', rows)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('root', type=Path)
    ap.add_argument('output', type=Path)
    ap.add_argument('--audit-dir', type=Path)
    a = ap.parse_args()
    extract(a.root, a.output, a.audit_dir)
