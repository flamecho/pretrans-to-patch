import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from extract_juliet import ROOT, load_adapter, source_text


def checksum(data):
    return hashlib.sha256(data).hexdigest()


adapter = load_adapter()
decoded, spans, dir_hash = source_text(adapter)
original = (ROOT / 'JULIET.CXT').read_bytes()
stats = json.loads((ROOT / 'final_stats.json').read_text('utf-8'))
assert dir_hash == stats['source_sha256']
ledger = (ROOT / 'final_records.jsonl').read_bytes()
assert checksum(ledger) == stats['records_sha256']
records = [json.loads(line) for line in ledger.splitlines()]
output = (ROOT.parent / '提取结果' / '[JP]ボクの彼氏はジュリエット.txt').read_bytes()
assert checksum(output) == stats['txt_sha256']
assert output.startswith(b'\xef\xbb\xbf') and output.endswith(b'\n') and b'\r' not in output
lines = output.decode('utf-8-sig').splitlines()
assert all(line.strip() and not re.search(r'[【】<>@{}\ufffd\ue000-\uf8ff]', line) for line in lines)
assert len(lines) == len(records) == stats['records']
observed = []
wait_index = 0
offset = 0
empty_waits = []
titles = []
members = []
speaker_sources = Counter()
for kind, chunk, size in adapter.mmap_le(original):
    if kind != 'XMED':
        continue
    source = original[chunk + 8:chunk + 8 + size]
    runs = adapter.text_runs(source)
    if not runs:
        continue
    script = ''.join(value for position, value in runs)
    start, end, dir_chunk, _, run_count = spans[len(members)]
    assert decoded[start:end] == script and start == offset and len(runs) == run_count
    scene = re.match(r'<SCENE (\w+)>', script)[1]
    members.append({'scene': scene, 'original_offset': chunk, 'dir_offset': dir_chunk,
                    'sha256': checksum(source), 'runs': [position for position, value in runs]})
    speaker = ''
    speaker_start = None
    parts = []
    for raw in script.splitlines(keepends=True):
        position = offset
        offset += len(raw)
        line = raw.rstrip('\r\n')
        if not line.strip() or line.startswith('//'):
            continue
        if not line.startswith('<'):
            assert '<' not in line and '>' not in line
            if not parts:
                text_start = position
            parts.append(line)
            continue
        assert re.fullmatch(r'(<[^<>]+>)+', line)
        if line in ('<w>', '<W>'):
            wait_index += 1
            if not parts:
                empty_waits.append(wait_index)
                continue
            body = parts[0] + ''.join(part.lstrip('　') for part in parts[1:])
            if speaker:
                body = body.removeprefix('　')
                speaker_sources[speaker_start] += 1
            record = records[len(observed)]
            assert record['char_start'] == text_start and record['char_end'] == position
            assert record['click_index'] == wait_index and record['display_boundary'] == line
            assert record['scene'] == scene and record['xmed'] == [f'XMED@0x{dir_chunk:X}']
            assert record['speaker_offset'] == speaker_start and (record['speaker'] or '') == speaker
            assert record['text'] == body and lines[len(observed)] == speaker + body, wait_index
            observed.append(speaker + body)
            parts.clear()
        elif line in ('<P>', '<p>'):
            assert not parts
            speaker = ''
            speaker_start = None
        elif line.startswith('<talk '):
            assert not parts
            speaker = line[6:-1].replace('】【', '・').strip('【】')
            speaker_start = position
        elif line.startswith('<title '):
            titles.append(line[7:-1])
        elif line.startswith('<select '):
            assert not parts
            fields = line[8:-1].split(',')
            assert len(fields) in (4, 6)
            for index in range(0, len(fields), 2):
                record = records[len(observed)]
                assert record['kind'] == 'option' and record['char_start'] == position
                assert record['scene'] == scene and record['ordinal'] == index // 2 + 1
                assert record['target'] == fields[index + 1] and record['text'] == fields[index]
                observed.append(fields[index])
    assert not parts and offset == end
assert offset == len(decoded) and len(members) == len(spans)
assert observed == lines and len(speaker_sources) == stats['counts']['talk']
assert titles == [entry['text'] for entry in stats['excluded'] if entry['kind'] == 'save_title']
assert empty_waits == [entry['click_index'] for entry in stats['excluded'] if entry['kind'] == 'empty_wait']
audit = {'source_sha256': checksum(original), 'txt_sha256': checksum(output), 'bytes': len(output),
         'lines': len(lines), 'characters_without_lf': sum(map(len, lines)), 'waits': wait_index,
         'empty_waits': empty_waits, 'talk_uses': dict(Counter(speaker_sources.values())),
         'excluded_titles': len(titles), 'verified_members': len(members), 'verified_lines': len(observed)}
print(json.dumps(audit))
(ROOT / 'click_audit.json').write_text(json.dumps(dict(audit, members=members), indent=2), encoding='utf-8')
