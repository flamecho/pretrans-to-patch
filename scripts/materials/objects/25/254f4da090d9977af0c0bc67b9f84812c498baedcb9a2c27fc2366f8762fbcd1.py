"""Independent final-ZIP readback; never launches a game or edits source inputs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from project import *
from pathlib import PurePosixPath
import zipfile
from intake_source import cpk
from font_format import read_font, utf8key
TITLE = '0100C1E0102B8000'
BUILD = '0706A033BC488BA23D1AB843365039AC6B9E6BBB000000000000000000000000'
PREFIX = f'atmosphere/contents/{TITLE}/romfs/CONTENTS/'
IPS = f'atmosphere/exefs_patches/Shinobi_ZH_1_1_0/{BUILD}.ips'

class MemoryCpk(cpk.CPK):

    def __init__(self, blob):
        self.blob = blob
        self.hdr = cpk.UTF(self._read(16, 1024)).rows[0]
        self.files = []
        self._build()
        assert len(self.entries) == self.hdr['Files']
        assert len({e['name'] for e in self.entries}) == len(self.entries)

    def _read(self, at, size):
        assert 0 <= at <= at + size <= len(self.blob)
        return self.blob[at:at + size]

    def raw(self, e):
        packed = self._read(e['offset'], e['FileSize'])
        plain = cpk.crilayla_decompress(packed) if packed.startswith(b'CRILAYLA') else packed
        assert len(plain) == e['ExtractSize']
        return plain

def main():
    dest = Path(sys.argv[1]).resolve()
    expected = {PREFIX + n for n in ('STORY_01.cpk', 'STORY_02.cpk', 'SYSTEM.cpk')} | {IPS}
    generic = load_file('shinobi_zip_audit', Path(_ptp_config.value('input_20bf1ced7d')))
    zip_proof = generic.verify(dest, 'SHA256SUMS.txt', ['atmosphere/'])
    inputs = json.loads((WORK / 'build/input_manifest.json').read_text('utf-8'))
    assert all((sha((WORK / p).read_bytes()) == digest for p, digest in inputs.items()))
    identity = json.loads((WORK / 'source_identity.json').read_text('utf-8'))
    original_members = json.loads((WORK / 'selected_members.json').read_text('utf-8'))
    assert all((sha((WORK / r['path']).read_bytes()) == r['sha256'] for r in original_members))
    targets = {f: {int(k): v for k, v in values.items()} for f, values in json.loads((WORK / 'build/script_targets.json').read_text('utf-8')).items()}
    table_rows = json.loads((WORK / 'layout/table_targets.json').read_text('utf-8'))
    tables = defaultdict(list)
    for r in table_rows:
        tables[r['file']].append(r)
    field_values = {}
    font_blobs = {}
    cpk_reports = []
    table_proofs = []
    script_proofs = []
    with zipfile.ZipFile(dest) as z:
        assert {i.filename for i in z.infolist() if i.filename.startswith('atmosphere/') and (not i.is_dir())} == expected
        assert not any((n.lower().endswith(('.xci', '.nsp', '.nca', '.nso', '.sqlite', '.keys')) for n in z.namelist()))
        for name in ('STORY_01.cpk', 'STORY_02.cpk', 'SYSTEM.cpk'):
            raw = z.read(PREFIX + name)
            source = (WORK / 'source_cpk' / name).read_bytes()
            old, new = (MemoryCpk(source), MemoryCpk(raw))
            assert [e['name'] for e in old.entries] == [e['name'] for e in new.entries]
            assert old.hdr['CpkMode'] == new.hdr['CpkMode'] == 2 and old.hdr['Align'] == new.hdr['Align'] == 2048
            allowed_header = {'ContentSize', 'EtocOffset', 'EnabledPackedSize', 'EnabledDataSize'}
            assert {k: v for k, v in old.hdr.items() if k not in allowed_header} == {k: v for k, v in new.hdr.items() if k not in allowed_header}
            io, isize = (old.hdr['ItocOffset'], old.hdr['ItocSize'])
            assert source[io:io + isize] == raw[io:io + isize] and old.itoc.rows == new.itoc.rows
            assert source[old.hdr['EtocOffset']:] == raw[new.hdr['EtocOffset']:]
            assert old.toc.columns == new.toc.columns
            changed = []
            untouched = 0
            for a, b, ta, tb in zip(old.entries, new.entries, old.toc.rows, new.toc.rows, strict=True):
                assert b['offset'] % 2048 == 0
                assert b['offset'] + b['FileSize'] <= new.hdr['EtocOffset']
                assert {k: v for k, v in ta.items() if k not in ('FileSize', 'ExtractSize', 'FileOffset', 'CRC')} == {k: v for k, v in tb.items() if k not in ('FileSize', 'ExtractSize', 'FileOffset', 'CRC')}
                before = source[a['offset']:a['offset'] + a['FileSize']]
                after = raw[b['offset']:b['offset'] + b['FileSize']]
                member = a['name']
                relative = Path(name).stem + '/' + member
                if before == after:
                    assert a['ExtractSize'] == b['ExtractSize']
                    untouched += 1
                else:
                    changed.append(member)
                    expected_file = WORK / 'build/changed' / relative
                    if member.endswith('.ffu'):
                        expected_file = WORK / 'fonts_final' / Path(member).name
                    assert expected_file.exists(), ('unexpected changed CPK member', relative)
                    assert new.raw(b) == expected_file.read_bytes()
                if member.endswith('.DAT'):
                    baseline = (WORK / 'source' / relative).read_bytes()
                    actual, proof = typed.verify(baseline, new.raw(b), targets.get(relative, {}))
                    assert actual == targets.get(relative, {})
                    field_values[relative] = actual
                    script_proofs.append({'file': relative, **proof, 'all_nontext_bytes_and_reference_topology_verified': True})
                    if len(script_proofs) % 65 == 0:
                        progress(f'最终ZIP独立回读：已核验{len(script_proofs)}/442个DAT的实际引用译文与未改动字节。')
                elif Path(member).name in tables:
                    rows = tables[Path(member).name]
                    original = (WORK / 'source' / relative).read_bytes()
                    patched = new.raw(b)
                    if rows[0]['kind'] == 'GSTL':
                        a_table, b_table = (gstl.read(original), gstl.read(patched))
                        chosen = {r['key']: r['target'] for r in rows}
                        assert len(a_table['rows']) == len(b_table['rows'])
                        prefix = bytearray(patched[:a_table['header'][11]])
                        for aa, bb in zip(a_table['rows'], b_table['rows'], strict=True):
                            assert (aa['id'], aa['key'], aa['key_offset']) == (bb['id'], bb['key'], bb['key_offset'])
                            assert bb['value'] == chosen.get(aa['key'], aa['value'])
                            struct.pack_into('<Q', prefix, a_table['header'][5] + aa['index'] * 24 + 16, aa['value_offset'])
                        struct.pack_into('<I', prefix, 40, a_table['header'][10])
                        assert bytes(prefix) == original[:len(prefix)]
                        assert patched[a_table['header'][11]:a_table['pool_end']] == original[a_table['header'][11]:a_table['pool_end']]
                    else:
                        a_table, b_table = (gbnl.read(original), gbnl.read(patched))
                        assert a_table['columns'] == b_table['columns']
                        assert a_table['header'][:10] + a_table['header'][11:] == b_table['header'][:10] + b_table['header'][11:]
                        chosen = {(r['row'], r['column']): r['target'] for r in rows}
                        prefix = bytearray(patched[:a_table['header'][11]])
                        for aa, bb in zip(a_table['values'], b_table['values'], strict=True):
                            key = (aa['row'], aa['column'])
                            assert key == (bb['row'], bb['column'])
                            assert bb['text'] == chosen.get(key, aa['text'])
                            struct.pack_into('<Q', prefix, aa['row'] * a_table['header'][7] + aa['column'], aa['offset'])
                        assert bytes(prefix) == original[:len(prefix)]
                        assert patched[a_table['header'][11]:a_table['pool_end']] == original[a_table['header'][11]:a_table['pool_end']]
                    table_proofs.append({'file': relative, 'selected_values': len(rows), 'all_active_values_keys_ids_scalars_checked': True})
                elif member.endswith('.ffu'):
                    font_blobs[Path(member).name] = new.raw(b)
            cpk_reports.append({'name': name, 'sha256': sha(raw), 'source_sha256': sha(source), 'members': len(new.entries), 'changed': changed, 'unchanged_packed_bytes_verified': untouched, 'itoc_and_tail_identical': True})
            progress(f'最终ZIP中{name}全部成员、ITOC及尾部检查完成。')
        patch = z.read(IPS)
    assert len(script_proofs) == 442 and len(font_blobs) == 3
    variants = 0
    segments = 0
    frozen = (WORK / 'wording_review/frozen_pages.jsonl').open(encoding='utf-8')
    planned = (WORK / 'layout/pages.jsonl').open(encoding='utf-8')
    for a, b in zip(frozen, planned, strict=True):
        a, b = (json.loads(a), json.loads(b))
        for old, new in zip(a['variants'], b['variants'], strict=True):
            actual = [field_values[a['file']][r['field']] for r in old['source_fields']]
            assert actual == new['field_values']
            assert ''.join((s.replace('#n', '') for s in actual)) == old['text']
            assert legacy.MACRO_RE.findall(''.join(actual).replace('#n', '')) == legacy.MACRO_RE.findall(old['text'])
            cursor = 0
            for part in new['display_segments']:
                n = part['source_field_count']
                assert actual[cursor:cursor + n] == part['field_values']
                assert ''.join((s.replace('#n', '') for s in actual[cursor:cursor + n])) == part['text']
                cursor += n
                segments += 1
            assert cursor == len(actual)
            variants += 1
    assert variants == 75538
    assert patch[:5] == b'PATCH' and patch[-3:] == b'EOF'
    at = int.from_bytes(patch[5:8], 'big')
    length = int.from_bytes(patch[8:10], 'big')
    assert len(patch) == 13 + length and at == 2408408
    original = (WORK / 'main.flat').read_bytes()
    mapped = at - 256
    before = '新しいセーブデータ'.encode() + b'\x00'
    after = ('新建存档数据'.encode() + b'\x00').ljust(length, b'\x00')
    assert length == len(before) and original[mapped:mapped + length] == before and (patch[10:-3] == after)
    reconstructed = original[:mapped] + after + original[mapped + length:]
    assert len(reconstructed) == len(original)
    all_text = []
    for values in targets.values():
        all_text.extend(values.values())
    all_text.extend((r['target'] for r in table_rows))
    all_text.extend(['新建存档数据', '片桐', '枫'])
    characters = set(re.sub('#[A-Za-z]+(?:\\[[^\\]]*\\])?', '', ''.join(all_text))) - set('\r\n\t')
    declared = set(json.loads((WORK / 'fonts_final/required_characters.json').read_text('utf-8')))
    assert characters <= declared, ('new undeclared required characters', ''.join(sorted(characters - declared)))
    native_proof = json.loads((WORK / 'native_analysis/approved_fonts_native_proof.json').read_text('utf-8'))
    fonts = []
    for name, raw in font_blobs.items():
        f = read_font(raw)
        source = read_font((WORK / 'original_fonts' / name).read_bytes())
        sample = read_font((WORK / 'font_previews/proposal_v2' / (name + '.candidate_sample.ffu')).read_bytes())
        assert f['prefix'] == source['prefix'] and f['footer'] == source['footer']
        assert all((utf8key(c) in f['mapping'] for c in declared))
        for key, i in source['mapping'].items():
            aa, bb = (source['glyphs'][i], f['glyphs'][f['mapping'][key]])
            assert (aa['width'], aa['height']) == (bb['width'], bb['height'])
            assert aa['bytes'][aa['pixel_bytes']:] == bb['bytes'][bb['pixel_bytes']:]
        for char in '少女王子物語夢愛希望':
            aa = f['glyphs'][f['mapping'][utf8key(char)]]
            bb = sample['glyphs'][sample['mapping'][utf8key(char)]]
            assert aa['bytes'] == bb['bytes'] and (aa['width'], aa['height']) == (bb['width'], bb['height'])
        prior = next((r for r in native_proof['font_native_coverage'] if r['native'] + '.ffu' == name))
        assert prior['font_sha256'] == sha(raw) and prior['checked'] == len(declared)
        fonts.append({'file': name, 'sha256': sha(raw), 'required_characters': len(declared), 'approved_ten_records_identical': True, 'native_cpu_lookup_proof_bound_to_packaged_bytes': True})
    old_release = Path(identity['previous_patch']['path'])
    assert old_release.exists() and sha(old_release.read_bytes()) == identity['previous_patch']['sha256']
    report = {'status': 'PASS', 'archive': str(dest), 'archive_bytes': dest.stat().st_size, 'archive_sha256': sha(dest.read_bytes()), 'zip_layer': zip_proof, 'runtime_payloads': sorted(expected), 'cpk': cpk_reports, 'scripts': len(script_proofs), 'display_variants': variants, 'display_segments': segments, 'table_values': sum((r['selected_values'] for r in table_proofs)), 'tables': table_proofs, 'fonts': fonts, 'native_save_label': '新建存档数据', 'native_literal_ips_records': 1, 'native_instructions_modified': 0, 'ips_reconstruction_sha256': sha(reconstructed), 'preserved_old_release_sha256': identity['previous_patch']['sha256'], 'runtime_tested': False, 'release_status': 'static-test-candidate', 'known_limits': ['Retail right clip / every UI geometry and maximum custom-name input not proven.', 'No game/OS/GPU execution; actual shader appearance and loader activation await user acceptance.', 'font_Normal active UI binding unproven; font glyphs and native readers are checked.']}
    dump('build/final_zip_verification.json', report)
    dump('build/final_script_readback.json', script_proofs)
    progress(f'最终ZIP独立检查通过：442个DAT、{variants}个显示分支、1254个表显示值、三套字体、1个纯文本IPS；成品{dest.stat().st_size}字节，runtime_tested:false，待用户验收。')
    print(json.dumps({k: v for k, v in report.items() if k not in ('cpk', 'runtime_payloads', 'tables', 'fonts')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
