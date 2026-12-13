"""Read-only Garnet PSP intake. Preserve native field identity, not flattened text."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from pathlib import Path
import collections
import hashlib
import json
import re
import sqlite3
import struct
import sys
import unicodedata
sys.path.insert(0, _ptp_config.value('input_0b052bcc2a'))
from cpk import CPK
from garnet_extract import _is_title_card, extract_text, parse_ops
W = Path(__file__).parent
OUT = W / 'intake'
OUT.mkdir(exist_ok=True)
(W / 'data0').mkdir(exist_ok=True)

def dump(name, data):
    (OUT / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf8')

def norm(s):
    return re.sub('\\s+', '', s).replace('#Name[1]', '美紅')

def main():
    db = sqlite3.connect((W / 'db/translation.sqlite').as_uri() + '?mode=ro', uri=True)
    donors = []
    exact = collections.defaultdict(list)
    normalized = collections.defaultdict(list)
    for id_, source, trans, origin in db.execute('select id,source,machineTrans,origin from artificialtrans order by id'):
        obj = json.loads(trans or '{}')
        target = obj.get('rengong')
        row = dict(id=id_, source=source, target=target, origin=origin)
        donors.append(row)
        if isinstance(target, str) and target:
            exact[source].append(row)
            normalized[norm(source)].append(row)
    dump('database_rows.json', donors)
    cpk = CPK(W / 'source/PSP_GAME/USRDIR/CPK/DATA0.CPK')
    fields = []
    pages = []
    shapes = collections.Counter()
    tail_signatures = collections.Counter()
    incomplete_payloads = []
    total_commands = 0
    source_chars = set()
    for n, e in enumerate(cpk.entries):
        data = cpk.raw(e)
        assert len(data) == e['ExtractSize'], e
        assert data.startswith(b'STCM2 File Make By Minku 07.0'), e
        fid = e['id']
        (W / 'data0' / f'{fid:04d}.stcm2').write_bytes(data)
        ops = parse_ops(data)
        end = struct.unpack_from('<I', data, 32)[0]
        assert ops and ops[-1]['off'] + ops[-1]['sz'] == end, fid
        total_commands += len(ops)
        for oi, op in enumerate(ops):
            shapes[op['cmd'], op['flag'], op['slots'], len(op['recs'])] += 1
            if not op['recs']:
                continue
            pos = op['off'] + 4 + op['slots'] * 12
            for ri, text in enumerate(op['recs']):
                a, q, one, size = struct.unpack_from('<4I', data, pos)
                assert (a, q, one) == (0, size // 4, 1)
                raw = data[pos + 16:pos + 16 + size].split(b'\x00')[0]
                assert raw.decode('cp932', 'replace') == text
                kind = 'other_consumer_unreviewed'
                if op['slots'] == 1 and op['cmd'] in (210, 211, 231):
                    kind = 'nameplate' if oi and ops[oi - 1]['cmd'] == 212 and (op['cmd'] == 210) else 'body_fragment'
                elif op['slots'] == 2 and op['cmd'] in (231, 236):
                    kind = 'choice'
                elif _is_title_card(ops, oi):
                    kind = 'title_card_candidate'
                if fid == 101:
                    kind = 'debug_' + kind
                fields.append(dict(selector=f"{fid:04d}:{op['off']:08x}:{ri}", script=fid, command_index=oi, command_offset=op['off'], command_size=op['sz'], cmd=op['cmd'], flag=op['flag'], slots=op['slots'], string_object=pos, allocation=size, raw_hex=raw.hex(), source=text, kind=kind))
                source_chars.update(text)
                pos += 16 + size
            if pos != op['off'] + op['sz'] - 12:
                incomplete_payloads.append([fid, op['off'], op['sz'], pos, op['recs'][:2]])
        if fid != 101:
            for pi, page in enumerate(extract_text(data)):
                candidates = exact.get(page)
                mode = 'exact_candidate'
                if not candidates:
                    candidates = normalized.get(norm(page))
                    mode = 'normalized_candidate'
                if not candidates:
                    candidates = []
                    mode = 'unmatched'
                pages.append(dict(script=fid, legacy_page=pi, source=page, match=mode, donor_ids=[r['id'] for r in candidates], targets=list(dict.fromkeys((r['target'] for r in candidates)))))
        if n % 60 == 0:
            print('scripts', n + 1, 'of', len(cpk.entries), flush=True)
    with (OUT / 'script_fields.jsonl').open('w', encoding='utf8', newline='\n') as f:
        for row in fields:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
    with (OUT / 'legacy_page_candidates.jsonl').open('w', encoding='utf8', newline='\n') as f:
        for row in pages:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
    dump('command_shapes.json', [dict(cmd=f'{k[0]:08x}', flag=k[1], slots=k[2], strings=k[3], count=v) for k, v in shapes.most_common()])
    dump('incomplete_payloads.json', incomplete_payloads)
    elf = (W / 'EBOOT.elf').read_bytes()
    native = []
    for low, high in [(1011404, 1062464), (2159048, 2325604)]:
        for m in re.finditer(b'[^\\x00-\\x08\\x0b-\\x1f]{2,}', elf[low:high]):
            raw = m.group()
            candidates = []
            for encoding in ['cp932', 'utf8']:
                try:
                    s = raw.decode(encoding)
                except UnicodeDecodeError:
                    continue
                if re.search('[ぁ-ヿ一-鿿]', s) and (not re.search('[\ue000-\uf8ff]', s)):
                    candidates.append(dict(encoding=encoding, text=s))
            if candidates:
                native.append(dict(offset=low + m.start(), address=142622636 + low + m.start(), bytes=len(raw), candidates=candidates))
    dump('native_string_candidates.json', native)
    dump('source_character_set.json', ''.join(sorted(source_chars)))
    summary = dict(scripts=len(cpk.entries), commands=total_commands, string_fields=len(fields), classes=dict(collections.Counter((r['kind'] for r in fields))), legacy_pages=len(pages), donor_candidates=dict(collections.Counter((r['match'] for r in pages))), ambiguous_donor_targets=sum((len(r['targets']) > 1 for r in pages)), incomplete_string_payloads=len(incomplete_payloads), native_literal_candidates=len(native), database_rows=len(donors), source_cpk_sha256=hashlib.sha256(cpk.f.seek(0) or cpk.f.read()).hexdigest(), translation_provenance='Archive declares unproofread DeepSeek-V4.1-Flash machine translation; rengong is a field name, not human provenance.', runtime_tested=False, formal_patch_built=False)
    dump('summary.json', summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
