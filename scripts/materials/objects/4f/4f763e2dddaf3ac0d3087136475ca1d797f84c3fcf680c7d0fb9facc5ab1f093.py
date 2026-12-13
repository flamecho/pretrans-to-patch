"""Read BWS patch from ZIP, check CPK member bytes and reconstructed display text."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
from collections import Counter, defaultdict
import argparse
import hashlib
import json
import struct
import tempfile
import zipfile
from build_bws_patch import CPK
from bws_ffu_font import read_uf, utf8key
from bws_stcm_rewrite import NAME, NAME_ZH, layout

def hash_bytes(data):
    return hashlib.sha256(data).hexdigest()

def verify(work, package):
    rows = defaultdict(list)
    with (work / 'aligned_rows.jsonl').open(encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            rows[row['file']].append(row)
    source = work / 'resources/CONTENTS'
    totals = Counter()
    required = set()
    font = None
    with zipfile.ZipFile(package) as z, tempfile.TemporaryDirectory(prefix='bws_verify_', dir=work) as temp:
        assert z.testzip() is None and len(z.namelist()) == len(set(z.namelist()))
        summary = json.loads(z.read('校验报告.json'))
        assert summary['runtime_tested'] is False
        prefix = 'atmosphere/contents/010049A022BA0000/romfs/CONTENTS/'
        manifest = {member: digest for digest, member in (line.split('  ', 1) for line in z.read('SHA256SUMS.txt').decode('ascii').splitlines())}
        assert set(manifest) == {prefix + 'DATA.cpk', prefix + 'SYSTEM.cpk'}
        for name in ('DATA.cpk', 'SYSTEM.cpk'):
            cpk = z.read(prefix + name)
            assert hash_bytes(cpk) == manifest[prefix + name]
            assert hash_bytes((source / name).read_bytes()) == summary['cpk'][name]['source_sha256']
            p = Path(temp) / name
            p.write_bytes(cpk)
            old = CPK(str(source / name))
            new = CPK(str(p))
            try:
                assert len(old.entries) == len(new.entries)
                for a, b in zip(old.entries, new.entries):
                    path = a['name']
                    assert path == b['name'] and a['id'] == b['id']
                    if name == 'DATA.cpk' and path in rows:
                        orig = (work / 'scripts' / path).read_bytes()
                        mod = new.raw(b)
                        assert len(mod) == b['ExtractSize'] == b['FileSize']
                        start, ops, refs = layout(orig)
                        disp_start, disp_ops, disp_refs = layout(mod)
                        assert start == disp_start and len(ops) == len(disp_ops) and (len(refs) == len(disp_refs))
                        pmap = dict(zip(ops, disp_ops))
                        for row in rows[path]:
                            texts = []
                            for off, role, rid, source_text, _ in row['records']:
                                cmd = off - (0 if role == 'TEXT' else 12)
                                slot = pmap[cmd] + (off - cmd) + 56
                                size = struct.unpack_from('<I', mod, slot - 4)[0]
                                assert struct.unpack_from('<I', mod, slot - 12)[0] * 4 == size
                                assert struct.unpack_from('<I', mod, slot - 24)[0] == rid
                                field = mod[slot:slot + size]
                                end = field.index(0)
                                assert not any(field[end:])
                                texts.append(field[:end].decode('utf-8'))
                            actual = ''.join(texts)
                            if any((NAME in record[3] for record in row['records'])):
                                assert NAME in actual and actual.replace(NAME, NAME_ZH) == row['translation']
                                totals['dynamic_name_groups'] += 1
                            else:
                                assert actual == row['translation']
                            required.update((c for c in actual.replace(NAME, '') if ord(c) >= 32))
                            totals[row['records'][0][1]] += 1
                        totals['commands'] += len(ops)
                        totals['scripts'] += 1
                    elif name == 'SYSTEM.cpk' and path == 'window/font/msgfont.ffu':
                        font = read_uf(new.raw(b))
                        original_font = read_uf(old.raw(a))
                        assert all((font.mapping[k] == v for k, v in original_font.mapping.items()))
                        assert len(font.glyphs) == 8232
                        totals['font_glyphs'] = len(font.glyphs)
                    else:
                        assert a['FileSize'] == b['FileSize'] and a['ExtractSize'] == b['ExtractSize']
                        assert old._read(a['offset'], a['FileSize']) == new._read(b['offset'], b['FileSize'])
                        totals['unchanged_cpk_members'] += 1
            finally:
                old.f.close()
                new.f.close()
    assert font and all((utf8key(c) in font.mapping for c in required))
    assert totals['TEXT'] == 49338 and totals['TITLE'] == 139 and (totals['OPTION'] == 64)
    assert totals['scripts'] == 194 and totals['commands'] == 560949 and (totals['dynamic_name_groups'] == 1649)
    assert totals['unchanged_cpk_members'] == 89
    totals['required_glyphs'] = len(required)
    return dict(totals)
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('package', type=Path)
    a = p.parse_args()
    totals = verify(a.work, a.package)
    print(json.dumps(totals, ensure_ascii=False), flush=True)
    print('ZIP independently verified', hash_bytes(a.package.read_bytes()), flush=True)
