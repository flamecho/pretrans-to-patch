"""Independently reparse the sealed ZIP/PSARC and publish only after success."""
import _ptp_source_config_c2377310ae as _ptp_config
from common import *
import importlib.util
import shutil
import struct
import zipfile
import zlib
from collections import Counter
import UnityPy
from PIL import Image

def independently_read_psarc(path):
    raw = path.read_bytes()
    magic, version, codec, toc_size, stride, count, blocksize, flags = struct.unpack_from('>4sI4sIIIII', raw)
    assert (magic, version, codec, stride, blocksize, flags) == (b'PSAR', 65540, b'zlib', 30, 65536, 0)
    assert count == 7 and 32 + 30 * count <= toc_size < len(raw)
    table = raw[32 + count * 30:toc_size]
    assert len(table) % 2 == 0
    lengths = struct.unpack('>' + str(len(table) // 2) + 'H', table)
    decoded = []
    blocks = []
    cursor = toc_size
    next_block = 0
    for i in range(count):
        entry = raw[32 + i * 30:32 + (i + 1) * 30]
        block_index = int.from_bytes(entry[16:20], 'big')
        size = int.from_bytes(entry[20:25], 'big')
        start = int.from_bytes(entry[25:30], 'big')
        assert block_index == next_block and start == cursor
        payload = []
        compressed = []
        remaining = size
        while remaining:
            n = lengths[next_block] or blocksize
            stored = raw[cursor:cursor + n]
            assert len(stored) == n
            expected = min(blocksize, remaining)
            part = zlib.decompress(stored) if n < expected else stored
            assert len(part) == expected
            payload.append(part)
            compressed.append(stored)
            remaining -= expected
            cursor += n
            next_block += 1
        data = b''.join(payload)
        assert len(data) == size
        decoded.append(data)
        blocks.append(compressed)
    assert cursor == len(raw) and next_block == len(lengths)
    names = decoded[0].decode('utf8').splitlines()
    assert len(names) == 6 and len(set(names)) == 6
    return (dict(zip(names, decoded[1:])), dict(zip(names, blocks[1:])))

def overlay_checks(actual_runtime):
    root = W / 'overlay_restore_simulation_v023'
    assert not root.exists()
    root.mkdir()
    results = []
    for label, source in [('matching_original', OLD / 'original'), ('previous_v022', OLD / 'accepted-v022/app' / TITLE)]:
        base = root / label
        game = base / 'game'
        backup = base / 'backup'
        before = {}
        for rel in PAYLOAD:
            src = source / rel
            digest = sha(src)
            before[rel] = digest
            for dest in [game / rel, backup / rel]:
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dest)
                assert sha(dest) == digest
        if label == 'matching_original':
            manifest = json.loads((W / 'release_v023/manifest.json').read_text('utf8'))
            for entry in manifest['files']:
                if entry.get('runtime_payload'):
                    rel = entry['path'].split('/', 2)[2]
                    assert before[rel] == entry['supported_original_sha256']
            targets = list(PAYLOAD)
        else:
            assert before == PAYLOAD
            targets = ['archive.psarc']
        for rel in targets:
            shutil.copyfile(actual_runtime / rel, game / rel)
        after = {rel: sha(game / rel) for rel in PAYLOAD}
        assert after['archive.psarc'] == sha(actual_runtime / 'archive.psarc')
        for rel in PAYLOAD:
            if rel != 'archive.psarc':
                assert after[rel] == PAYLOAD[rel]
        for rel in targets:
            shutil.copyfile(backup / rel, game / rel)
        restored = {rel: sha(game / rel) for rel in PAYLOAD}
        assert restored == before
        assert {p.relative_to(game).as_posix() for p in game.rglob('*') if p.is_file()} == set(PAYLOAD)
        results.append(dict(scenario=label, installed_targets=targets, backup_hashes=before, restored_hashes=restored, status='PASS'))
    return results

def main():
    staged = json.loads((W / 'package-staged.json').read_text('utf8'))
    package = Path(staged['stage_zip'])
    destination = Path(staged['intended_release'])
    assert sha(BASE) == BASE_SHA and sha(package) == staged['sha256']
    assert not destination.exists(), 'Do not overwrite existing release.'
    spec = importlib.util.spec_from_file_location('sealed_zip_verifier', S / 'scripts/verify_patch_zip.py')
    verifier = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(verifier)
    zipcheck = verifier.verify(package, 'manifest.json', [])
    readback = W / 'sealed_readback_v023'
    assert not readback.exists()
    readback.mkdir()
    with zipfile.ZipFile(package) as z:
        manifest = json.loads(z.read('manifest.json'))
        assert z.testzip() is None
        assert sorted((n for n in z.namelist() if n.startswith('app/'))) == sorted(manifest['runtime_whitelist'])
        assert set(manifest['runtime_whitelist']) == {f'app/{TITLE}/{r}' for r in PAYLOAD}
        for rel, digest in PAYLOAD.items():
            data = z.read(f'app/{TITLE}/{rel}')
            if rel != 'archive.psarc':
                assert sha(data) == digest
            path = readback / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
    final, final_blocks = independently_read_psarc(readback / 'archive.psarc')
    baseline, baseline_blocks = independently_read_psarc(OLD / 'accepted-v022/app' / TITLE / 'archive.psarc')
    assert list(final) == list(baseline)
    changed = [n for n in final if final[n] != baseline[n]]
    assert changed == ['Media/resources.assets', 'Media/resources.assets.resS']
    for name in final:
        if name not in changed:
            assert final_blocks[name] == baseline_blocks[name]
    media = readback / 'Media'
    for name in ['resources.assets', 'resources.assets.resS']:
        (media / name).write_bytes(final['Media/' + name])
    newenv = UnityPy.load(str(media / 'resources.assets'))
    actual = {o.path_id: o for o in newenv.objects}
    oldenv = UnityPy.load(str(W / 'baseline/Media/resources.assets'))
    prior = {o.path_id: o for o in oldenv.objects}
    assert set(actual) == set(prior)
    differences = [pid for pid in sorted(actual) if actual[pid].get_raw_data() != prior[pid].get_raw_data()]
    assert differences == [10]
    before_tree = prior[10].read_typetree()
    after_tree = actual[10].read_typetree()
    excluded = {'image data', 'm_StreamData', 'm_TextureFormat', 'm_CompleteImageSize'}
    assert {k: v for k, v in before_tree.items() if k not in excluded} == {k: v for k, v in after_tree.items() if k not in excluded}
    assert after_tree['m_TextureFormat'] == 9 and after_tree['m_CompleteImageSize'] == 33554432
    assert not after_tree['image data'] and after_tree['m_StreamData'] == {'offset': 0, 'size': 33554432, 'path': 'resources.assets.resS'}
    external = final['Media/resources.assets.resS']
    assert len(external) == 33554432
    a, l = Image.frombytes('LA', (4096, 4096), external).split()
    decoded = Image.merge('RGBA', (l, l, l, a)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    baseline_atlas = Image.frombytes('RGBA', (4096, 4096), bytes(before_tree['image data'])).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    assert decoded.tobytes() == baseline_atlas.tobytes()
    font = actual[4384].read_typetree()
    assert font == prior[4384].read_typetree() and len(font['m_CharacterRects']) == 14613
    hashes = json.loads((W / 'candidate_v023/glyph_pixel_hashes.json').read_text('utf8'))
    verified = []
    for glyph in font['m_CharacterRects']:
        assert not glyph['flipped']
        uv = glyph['uv']
        left = round(uv['x'] * 4096)
        top = round((1 - uv['y']) * 4096)
        right = round((uv['x'] + uv['width']) * 4096)
        bottom = round((1 - uv['y'] - uv['height']) * 4096)
        assert 0 <= left < right <= 4096 and 0 <= top < bottom <= 4096
        pixels = decoded.crop((left, top, right, bottom)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        expected = hashes[str(glyph['index'])]
        assert list(pixels.size) == expected['size'] and sha(pixels.tobytes()) == expected['rgba_sha256']
        verified.append(glyph['index'])
    wrong = Image.merge('RGBA', (a, a, a, l)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    assert wrong.tobytes() != baseline_atlas.tobytes()
    native = (W / 'eboot.elf').read_bytes()
    assert struct.unpack_from('<III', native, 16293704 + 9 * 12) == (9, 117452800, 9)
    assert struct.unpack_from('<I', native, 15775772 + 224 + 9 * 4)[0] == 2
    overlays = overlay_checks(readback)
    counts = Counter((o.type.name for o in actual.values()))
    summary = dict(status='PASS_FINAL_ZIP_PSARC_EXTERNAL_STREAM_ALL_GLYPHS_AND_OVERLAY_RESTORE', version='0.2.3', title_id=TITLE, zip_sha256=sha(package), zip_bytes=package.stat().st_size, independent_zip_manifest_crc=zipcheck, independent_psarc_parser=True, changed_psarc_members=changed, other_four_psarc_members_and_compressed_blocks_identical=True, object_count=len(actual), changed_unity_objects=differences, all_other_4423_objects_raw_byte_identical=True, unchanged_textasset_count=counts['TextAsset'], all_14613_glyphs_size_uv_metric_and_rgba_verified=True, font_object_raw_byte_identical=True, full_rgba_sha256=sha(decoded.tobytes()), wrong_channel_order_negative_control_detected=True, font_bytes_before=67108864, font_bytes_after=33554432, font_storage_reduction_percent=50, source_original_font_bytes_corrected=8388608, serialized_inline_font_bytes_after=0, native_gxm_format='0x07003000 / U8U8_RGGG', native_row_stride_bytes=8192, exact_paired_dll_and_native_self_unchanged=True, overlay_restore_simulations=overlays, runtime_tested=False, game_installed=False, gpu_verified=False, peak_memory_measured=False, save_error_fixed=False)
    save(DOC / 'v0.2.3_最终封包独立核验.json', summary)
    with package.open('rb') as source, destination.open('xb') as target:
        shutil.copyfileobj(source, target, 8 << 20)
    assert sha(destination) == summary['zip_sha256'] and destination.stat().st_size == summary['zip_bytes']
    published_verification = verifier.verify(destination, 'manifest.json', [])
    summary.update(path=str(destination), published_zip_manifest_crc=published_verification)
    save(DOC / 'v0.2.3_最终封包独立核验.json', summary)
    save(destination.with_suffix('.静态核验.json'), summary)
    destination.with_suffix('.sha256.txt').write_text(summary['zip_sha256'] + '  ' + destination.name + '\n', 'utf8')
    note = f"# TYB MAIN v0.2.3 字库内存优化候选\n\n交付：`{destination}`\n\nSHA-256：`{summary['zip_sha256']}`，{summary['zip_bytes']:,}{_ptp_config.value('text_data_7f4ad50c5c')}{counts['TextAsset']}{_ptp_config.value('text_data_4dd407950d')}"
    (DOC / 'v0.2.3_交付说明.md').write_text(note, 'utf8')
    sources = DOC / '本次构建与核验源码'
    sources.mkdir(exist_ok=True)
    for name in ['common.py', 'build_font_candidate.py', 'package_candidate.py', 'verify_and_publish.py', 'prove_native_la88.py', 'texture_upload_evidence.py']:
        shutil.copyfile(W / name, sources / name)
    log(f"v0.2.3已交付：{destination.name}，SHA256 {summary['zip_sha256']}。最终ZIP/独立PSARC、外置流、14613字形、4423未改对象及两种隔离覆盖恢复均通过；未安装/运行，实机存档待复测。")
    print(json.dumps({k: summary[k] for k in ['status', 'path', 'zip_bytes', 'zip_sha256', 'unchanged_textasset_count', 'runtime_tested', 'game_installed']}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
