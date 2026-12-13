# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""今宵两分册：核对匹配的三份 DLC NCA 并导出独立 SCB 资源包。"""
import argparse
import collections
import contextlib
import hashlib
import io
import json
import re
import struct
from pathlib import Path
import nsp_plainromfs as nr
import switch_nca as sn
from _lib.bezel_voltage import members, scb, unpack
EDITIONS = {'kiryu': {72172149641113601: ('910766', 4), 72172149641113602: ('910267', 4), 72172149641113603: ('910564', 4)}, 'miyabi': {72270899529175041: ('910171', 4), 72270899529175042: ('910459', 4), 72270899529175043: ('910651', 3)}}
SCRIPT = re.compile('Archive/script~(ja|en)~(\\d{9})\\.scb\\.nxonnx32\\.bea')

def extract(source, out, keyset, edition='kiryu'):
    expected = EDITIONS[edition]
    keys = sn.load_keys(str(keyset))
    summaries = []
    seen = set()
    for path in sorted(source.rglob('*.nsp')):
        entries = nr.pfs0(str(path))
        tickets = [e for e in entries if e[0].endswith('.tik')]
        if len(tickets) != 1:
            raise ValueError('expected one DLC ticket: ' + path.name)
        content = max((e for e in entries if e[0].endswith('.nca') and 'cnmt' not in e[0]), key=lambda e: e[2])
        with path.open('rb') as f:
            f.seek(tickets[0][1])
            ticket = f.read(tickets[0][2])
        with contextlib.redirect_stdout(io.StringIO()):
            nca = nr.Nca(str(path), content[1], keys, ticket)
        try:
            title = struct.unpack_from('<Q', nca.hdr, 528)[0]
            if title not in expected or title in seen:
                raise ValueError('wrong or duplicate DLC title: %016X' % title)
            seen.add(title)
            if any(struct.unpack_from('<QQ', nca.fsh, 376)):
                raise ValueError('compressed DLC requires another NCA reader')
            levels = [struct.unpack_from('<QQI', nca.fsh, 24 + i * 24) for i in range(6)]
            view = nr.SecView(nca, levels[-1][0])
            block = view.read(0, min(1 << levels[-1][2], levels[-1][1]))
            expected_hash = nca.read(levels[-2][0], 32)
            if hashlib.sha256(block).digest() != expected_hash:
                raise ValueError('DLC first RomFS block hash mismatch')
            files, base = nr.parse_romfs(view)
            scripts = collections.defaultdict(set)
            payloads = []
            for name, off, size in files:
                match = SCRIPT.fullmatch(name)
                if not match:
                    continue
                language, sid = match.groups()
                if not sid.startswith(expected[title][0]):
                    raise ValueError('DLC script belongs to another route: ' + sid)
                data = view.read(off, size)
                entries_in = members(data)
                if len(entries_in) != 1 or entries_in[0][0] != f'script/{language}/{sid}.scb':
                    raise ValueError('DLC internal member differs from path')
                raw = unpack(data, entries_in[0])
                scb(raw)
                scripts[language].add(sid)
                payloads.append((name, data))
            expected_ids = {expected[title][0] + f'{i:02d}1' for i in range(1, expected[title][1] + 1)}
            if scripts['ja'] != expected_ids or scripts['en'] != expected_ids:
                raise ValueError('DLC chapter coverage differs from registration')
            for name, data in payloads:
                dest = out / name
                if dest.exists() and dest.read_bytes() != data:
                    raise ValueError('DLC payload conflicts: ' + str(dest))
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
            summaries.append({'title_id': f'{title:016X}', 'nsp': path.name, 'nsp_bytes': path.stat().st_size, 'romfs_files': len(files), 'ja': sorted(scripts['ja']), 'en': sorted(scripts['en']), 'first_romfs_block_hash': 'PASS'})
        finally:
            nca.f.close()
    if seen != set(expected):
        raise ValueError('expected the three ' + edition + '-volume DLC packages')
    manifest = {'edition': edition, 'dlc_packages': len(summaries), 'ja': sum((len(s['ja']) for s in summaries)), 'en': sum((len(s['en']) for s in summaries)), 'packages': summaries}
    (out / 'dlc_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(manifest, ensure_ascii=False, indent=2))

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('nsp_directory', type=Path)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--keyset', type=Path, required=True)
    p.add_argument('--edition', choices=sorted(EDITIONS), default='kiryu')
    a = p.parse_args()
    extract(a.nsp_directory, a.out, a.keyset, a.edition)
if __name__ == '__main__':
    main()
