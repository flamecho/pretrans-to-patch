"""Read packaged bytes afresh; independent typed and active table-pointer checks."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_4926b2fba5 as _ptp_config
from pathlib import Path
from collections import Counter
import sys, json, zipfile, hashlib, struct
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK), _ptp_config.value('input_1d6a56aa0c'), _ptp_config.value('input_317fc63674'), _ptp_config.value('input_fb08fce559')]
from ghp_revision_format import verify
from bws_gbnl import read as gbread
from bws_ffu_font import read_uf, utf8key
from cpk import CPK
from verify_switch_patch_zip import verify as zip_verify
from semantic_layout import strip_soft
from prepare_revision import dump
import ghp_font_repair as fontproof
fontproof.WORK = WORK

def sha(b):
    return hashlib.sha256(b).hexdigest()

def main():
    record = json.loads((WORK / 'release_record.json').read_text('utf-8'))
    archive = Path(record['archive'])
    summary = record['summary']
    assert sha(archive.read_bytes()) == record['sha256']
    generic = zip_verify(archive, 'SHA256SUMS.txt', ['atmosphere/'])
    scripts = json.loads((WORK / 'revision_script_proofs.json').read_text('utf-8'))
    tables = json.loads((WORK / 'revision_table_proofs.json').read_text('utf-8'))
    cpks = summary['cpk']
    counts = Counter()
    readback = WORK / 'package_readback'
    readback.mkdir(exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        files = [n for n in z.namelist() if n.startswith('atmosphere/')]
        assert len(files) == 4
        ipsname, = [n for n in files if n.endswith('.ips')]
        assert summary['build_id'] in ipsname
        ips = z.read(ipsname)
        image = bytearray((WORK / 'main.flat').read_bytes())
        at = 5
        last = 0
        assert ips[:5] == b'PATCH' and ips[-3:] == b'EOF'
        while at < len(ips) - 3:
            off = int.from_bytes(ips[at:at + 3], 'big') - 256
            n = int.from_bytes(ips[at + 3:at + 5], 'big')
            at += 5
            assert last <= off and n > 0 and (off + n <= len(image))
            image[off:off + n] = ips[at:at + n]
            at += n
            last = off + n
            counts['ips_records'] += 1
        assert at == len(ips) - 3 and sha(image) == summary['patched_flat_sha256']
        assert image == (WORK / 'main.revision.flat').read_bytes()
        for r in json.loads((WORK / 'reviewed_native_translations.json').read_text('utf-8')):
            p = r['offset']
            assert image[p:p + r['bytes']].split(b'\x00', 1)[0].decode() == r['translation']
            counts['native_strings'] += 1
        for name, info in cpks.items():
            member = f"atmosphere/contents/{summary['title_id']}/romfs/{name}"
            payload = z.read(member)
            assert sha(payload) == info['output_sha256']
            dest = readback / name
            dest.write_bytes(payload)
            baseline = CPK(str(WORK / 'baseline' / name))
            final = CPK(str(dest))
            stem = Path(name).stem
            try:
                assert [r['name'] for r in baseline.entries] == [r['name'] for r in final.entries]
                changed = set()
                for old, new in zip(baseline.entries, final.entries):
                    p = new['name']
                    key = stem + '/' + p
                    if p not in info['updated_members']:
                        assert old['ExtractSize'] == new['ExtractSize']
                        assert baseline._read(old['offset'], old['FileSize']) == final._read(new['offset'], new['FileSize'])
                        counts['unchanged_packed_members'] += 1
                        continue
                    changed.add(p)
                    blob = final.raw(new)
                    if key in scripts:
                        proof = scripts[key]
                        assert sha(blob) == proof['output_sha256']
                        values = {int(k): v for k, v in proof['targets'].items()}
                        verify(baseline.raw(old), blob, values)
                        counts['scripts_inverse_verified'] += 1
                        counts['changed_script_fields'] += len(values)
                    elif p.startswith('DATABASE/'):
                        table = tables[Path(p).name]
                        active = gbread(blob)
                        expected = {(r['row'], r['column']): r['translation'] for r in table['values']}
                        original = gbread(baseline.raw(old))
                        assert active['columns'] == original['columns']
                        for a, b in zip(original['values'], active['values']):
                            assert b['text'] == expected.get((a['row'], a['column']), a['text'])
                        counts['active_gbnl_display_fields'] += len(expected)
                        counts['tables'] += 1
                    elif p.startswith('WINDOW/FONT/'):
                        label = Path(p).stem
                        expected = summary['font_faces'][label]
                        assert sha(blob) == expected['sha256']
                        f = read_uf(blob)
                        required = set(json.loads((WORK / 'required_characters.json').read_text('utf-8')))
                        assert len(f.glyphs) == expected['glyphs']
                        for c in required:
                            assert utf8key(c) in f.mapping
                        fontproof.native_font_proof(blob, required)
                        setting = json.loads((WORK / 'fonts' / (label + '.json')).read_text('utf-8'))
                        for rec in setting['font']['sample_records']:
                            w, h, b = f.glyphs[f.mapping[utf8key(rec['character'])]]
                            assert sha(struct.pack('>BBHI', w, h, len(b), 0) + b) == rec['sha256']
                        counts['fonts_native_checked'] += 1
                        counts['approved_sample_records'] += 10
                    else:
                        raise AssertionError(('unexpected patch member', key))
                assert changed == set(info['updated_members'])
            finally:
                baseline.f.close()
                final.f.close()
    for line in (WORK / 'layout_fields.jsonl').open(encoding='utf-8'):
        row = json.loads(line)
        assert strip_soft(row['layout']) == strip_soft(row['reviewed'])
        counts['frozen_fields_checked'] += 1
    assert counts['scripts_inverse_verified'] == len(scripts) and counts['tables'] == 6 and (counts['fonts_native_checked'] == 2)
    baselinepath = Path(json.loads((WORK / 'baseline_audit_summary.json').read_text('utf-8'))['baseline_zip'])
    assert sha(baselinepath.read_bytes()) == summary['baseline_zip_sha256']
    result = {'status': 'PASS', 'archive': record['archive'], 'sha256': record['sha256'], 'bytes': record['bytes'], 'counts': dict(counts), 'generic_zip': generic, 'baseline_preserved': True, 'runtime_tested': False}
    dump('final_verification.json', result)
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
