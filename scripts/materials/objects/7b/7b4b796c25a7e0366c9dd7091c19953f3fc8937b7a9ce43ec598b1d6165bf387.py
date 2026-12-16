"""Independent packaged native resources, font and whitelist deployment verification."""
from collections import Counter
import importlib.util
import shutil
import sys
import zipfile
from project import *
sys.path.insert(0, str(DEPS))
import UnityPy
from build_font_preview import glyph_mask
from extract_visible_records import parse
from title_psarc import Psarc
from write_translated_scripts import control_signature


def main():
    release = json.loads((WORK / 'release_candidate.json').read_text('utf8'))
    package = Path(release['archive'])
    generic_path = PATCH_SKILL / 'scripts/verify_patch_zip.py'
    spec = importlib.util.spec_from_file_location('native_zip_verifier', generic_path)
    generic = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generic)
    zipproof = generic.verify(package, 'manifest.json', [])
    readback = WORK / 'package_readback'
    readback.mkdir(exist_ok=True)
    with zipfile.ZipFile(package) as archive:
        manifest = json.loads(archive.read('manifest.json'))
        wanted = {'rePatch/PCSG01048/archive.psarc', 'rePatch/PCSG01048/Media/Managed/Assembly-CSharp.dll'}
        assert set(manifest['runtime_whitelist']) == wanted
        assert {n for n in archive.namelist() if n.startswith('rePatch/')} == wanted
        assert manifest['runtime_tested'] is False
        for rel, digest in manifest['build_inputs'].items():
            filename = {
                'frozen_script_wording_sha256': 'script_translation_frozen.json',
                'script_layout_plan_sha256': 'script_layout_plan.json',
                'script_build_ledger_sha256': 'script_build_ledger.json',
                'managed_layout_plan_sha256': 'managed_layout_plan.json',
                'font_advance_map_sha256': 'font_advance_map.json',
            }[rel]
            assert digest == sha(WORK / filename), filename
        for item in manifest['files']:
            if item['runtime_payload']:
                rel = item['path'].removeprefix('rePatch/PCSG01048/')
                assert item['supported_original_sha256'] == sha(WORK / 'dec' / rel)
                assert item['supported_original_size'] == (WORK / 'dec' / rel).stat().st_size
        assert not any(n.lower().endswith(('.exe', '.vpk', '.pkg', '.bin', '.bat', '.ps1')) for n in archive.namelist())
        for name in wanted:
            target = readback / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(name))
    source_psarc = Psarc(WORK / 'dec/archive.psarc')
    packed_psarc = Psarc(readback / 'rePatch/PCSG01048/archive.psarc')
    assert source_psarc.names == packed_psarc.names
    assert [e['digest'] for e in source_psarc.entries] == [e['digest'] for e in packed_psarc.entries]
    assert (source_psarc.version, source_psarc.flags, source_psarc.block_size) == (packed_psarc.version, packed_psarc.flags, packed_psarc.block_size)
    for name in source_psarc.names:
        if name != 'Media/resources.assets':
            assert source_psarc.read(name) == packed_psarc.read(name), name
            assert source_psarc.blocks(source_psarc.byname[name]) == packed_psarc.blocks(packed_psarc.byname[name]), name
    sourceenv = UnityPy.load(str(WORK / 'psarc/Media/resources.assets'))
    resource_path = readback / 'resources.assets'
    resource_path.write_bytes(packed_psarc.read('Media/resources.assets'))
    packedenv = UnityPy.load(str(resource_path))
    original = {o.path_id: o for o in sourceenv.objects}
    actual = {o.path_id: o for o in packedenv.objects}
    assert set(original) == set(actual)
    ledger = json.loads((WORK / 'script_build_ledger.json').read_text('utf8'))
    changed = {pid for pid in original if original[pid].get_raw_data() != actual[pid].get_raw_data()}
    assert changed <= {10, 4384} | {r['path_id'] for r in ledger}
    inventory = {r['path_id']: r for r in json.loads((WORK / 'textasset_inventory.json').read_text('utf8'))}
    frozen = json.loads((WORK / 'script_translation_frozen.json').read_text('utf8'))
    expected = {}
    for row in frozen:
        expected.setdefault(row['path_id'], []).append(row)
    scriptdir = readback / 'scripts'
    scriptdir.mkdir(exist_ok=True)
    fields_verified = 0
    for row in ledger:
        pid = row['path_id']
        tree = actual[pid].read_typetree()
        data = tree['m_Script'].encode('utf8', errors='surrogateescape')
        assert data.startswith(b'\xff\xfe')
        text = data[2:].decode('utf-16le')
        assert sha(row['path']) == row['sha256'], pid
        assert text == Path(row['path']).read_text('utf8'), (pid, 'packaged soft breaks differ from final ledger')
        path = scriptdir / f'{pid}.txt'
        path.write_text(text, encoding='utf8', newline='')
        decoded = parse({**inventory[pid], 'path': str(path)})
        assert len(decoded) == len(expected[pid]), pid
        for e, a in zip(expected[pid], decoded):
            assert (e['id'], e['role'], e['target']) == (a['id'], a['role'], a['source']), e['id']
            fields_verified += 1
        before = Path(inventory[pid]['path']).read_text('utf8')
        assert control_signature(before) == control_signature(text), pid
    fullfontenv = UnityPy.load(str(WORK / 'complete_font/resources.assets'))
    fullfont = {o.path_id: o for o in fullfontenv.objects}
    for pid in (10, 4384):
        assert fullfont[pid].get_raw_data() == actual[pid].get_raw_data(), pid
    font = actual[4384].read_typetree()
    atlas = actual[10].read().image.getchannel('A')
    glyphs = {g['index']: g for g in font['m_CharacterRects']}
    proof = json.loads((WORK / 'font_glyph_proof.json').read_text('utf8'))
    for cp, g in glyphs.items():
        mask = glyph_mask(atlas, g)
        assert hashlib.sha256(mask.tobytes()).hexdigest() == proof[chr(cp)]['alpha_sha256'], cp
        assert g['advance'] == proof[chr(cp)]['advance'], cp
    ui = json.loads((WORK / 'managed_layout_plan.json').read_text('utf8'))
    corpus = {c for r in frozen + ui for c in r['target'].replace('%name%', '千寻') if c not in '\r\n\t\x00'}
    # Markup is ASCII already represented in the font; no absent display codepoints.
    missing = sorted(c for c in corpus if ord(c) not in glyphs)
    assert not missing, missing

    # Isolated manual overlay/remove simulation. Original game files are never touched.
    simulation = WORK / 'manual_overlay_simulation'
    app = simulation / 'original_app/PCSG01048'
    overlay = simulation / 'ux0/rePatch/PCSG01048'
    other = simulation / 'ux0/rePatch/OTHER_TITLE/keep.txt'
    other.parent.mkdir(parents=True, exist_ok=True)
    other.write_text('preserve other titles', encoding='utf8')
    source_hashes = {}
    for rel in ['archive.psarc', 'Media/Managed/Assembly-CSharp.dll']:
        original_file = app / rel
        original_file.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(WORK / 'dec' / rel, original_file)
        source_hashes[rel] = sha(original_file)
        target = overlay / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(readback / 'rePatch/PCSG01048' / rel, target)
        assert sha(target) == sha(WORK / 'build' / rel)
    # Every removal target is explicitly constrained to this isolated overlay.
    for rel in ['archive.psarc', 'Media/Managed/Assembly-CSharp.dll']:
        target = (overlay / rel).resolve()
        assert target.is_relative_to(simulation.resolve()) and target.is_relative_to(overlay.resolve())
        target.unlink()
    (overlay / 'Media/Managed').rmdir()
    (overlay / 'Media').rmdir()
    overlay.rmdir()
    assert other.read_text('utf8') == 'preserve other titles'
    assert all(sha(app / rel) == value for rel, value in source_hashes.items())
    report = {'status': 'PASS', 'package': str(package), 'bytes': package.stat().st_size, 'sha256': sha(package), 'zip': zipproof, 'script_files': len(ledger), 'script_fields_verified': fields_verified, 'all_controls_preserved': True, 'unchanged_native_objects': len(original) - len(changed), 'psarc_other_members_and_compressed_blocks_unchanged': True, 'font_glyphs_verified_pixelwise': len(glyphs), 'final_corpus_characters': len(corpus), 'missing_glyphs': missing, 'approved_full_font_bytes_identical': True, 'runtime_files': sorted(wanted), 'manual_overlay_and_removal_simulation': 'PASS', 'source_game_files_unchanged_by_simulation': True, 'other_title_untouched': True, 'runtime_tested': False, 'managed_independent_readback': 'required separately on package_readback/rePatch/PCSG01048/Media/Managed/Assembly-CSharp.dll'}
    save(DURABLE / '最终压缩包原生资源独立回读.json', report)
    save(WORK / 'release_resource_readback.json', report)
    log(f'正式ZIP资源独立回读通过：{fields_verified}条显示字段、{len(ledger)}份脚本、{len(glyphs)}个字形逐字像素；全文{len(corpus)}字符缺字0，PSARC非目标成员压缩块未改。隔离手动覆盖/移除模拟通过，运行文件仅2个。托管包内独立回读单列。')
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)


if __name__ == '__main__':
    main()
