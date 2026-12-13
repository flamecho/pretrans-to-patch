"""Independently verify final lines against physical original source records."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import collections, hashlib, importlib.util, json
ROOT = Path(__file__).resolve().parent
target = ROOT.parent / '提取结果/[PC-JP]Riddle Garden.txt'
raw = target.read_bytes()
assert raw.startswith(b'\xef\xbb\xbf') and b'\r' not in raw and raw.endswith(b'\n')
lines = raw.decode('utf-8-sig').splitlines()
maps = json.loads((ROOT / 'source_map.json').read_text(encoding='utf8'))
source = {p.name: p.read_bytes().decode('cp932').splitlines() for p in (ROOT / 'scripts').glob('*.sc')}
seen = set()
mismatches = []
names = set()
named_exceptions = []
assert len(lines) == len(maps) == 37379
for r, text in zip(maps, lines):
    key = (r['file'], r['line'], r.get('choice', 0))
    assert key not in seen, key
    seen.add(key)
    original = source[r['file']][r['line'] - 1]
    if r['command'] == '.message':
        cols = original.split('\t')
        assert len(cols) == 5
        expected = (cols[3] + cols[4]).replace('$p', 'コレット').replace('\\n', '')
        names.add(cols[3])
        if cols[3] and (not cols[4].startswith(('「', '『'))):
            named_exceptions.append(key)
    else:
        expected = original.split()[r['choice']].rsplit(':', 1)[0].replace('$p', 'コレット')
    if text != expected:
        mismatches.append(key)
    assert text and '�' not in text and (not any((ord(c) < 32 for c in text)))
assert not mismatches, mismatches
skill = Path(_ptp_config.value('input_eef05f48cd'))
spec = importlib.util.spec_from_file_location('rg_quality', skill)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
candidates = []
for i, current in enumerate(lines):
    remaining = len(current)
    parts = []
    for j in range(i - 1, -1, -1):
        part = lines[j]
        if not part or len(part) > remaining or (not current.endswith(part, 0, remaining)):
            break
        remaining -= len(part)
        parts.append(j + 1)
        if remaining == 0:
            if len(parts) >= 2:
                candidates.append(dict(output_line=i + 1, parts=list(reversed(parts)), sources=[dict(file=maps[n - 1]['file'], line=maps[n - 1]['line'], command=maps[n - 1]['command']) for n in list(reversed(parts)) + [i + 1]]))
            break
assert len(candidates) == module.merged_candidates(lines) == 15
duplicates = [i + 1 for i in range(1, len(lines)) if lines[i] == lines[i - 1]]
audit = dict(rows=len(lines), sha256=hashlib.sha256(raw).hexdigest(), mismatches=mismatches, speakers=sorted(names), named_special_quotation=named_exceptions, concatenation_candidates=candidates, adjacent_repeats=[dict(output_line=n, text=lines[n - 1], sources=maps[n - 2:n]) for n in duplicates])
(ROOT / 'source_validation.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding='utf8')
print('PASS: all 37379 rows exactly match original source; each source record/choice occurs once.')
print('speakers', sorted(names), 'named special quotation', named_exceptions)
print('concat', candidates)
print('adjacent repeats', audit['adjacent_repeats'])
