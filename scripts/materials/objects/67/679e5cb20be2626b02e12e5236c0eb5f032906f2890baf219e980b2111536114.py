"""Package a native member-relative XOR/copy patch, never a complete game."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import hashlib
import json
import shutil
import struct
import zipfile
from resume_intake import WORK, REPORT, save, progress

def sha(data):
    return hashlib.sha256(data).hexdigest()

def file_sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def ranges(blob):
    first = struct.unpack_from('<I', blob)[0]
    assert first == 86016
    result = []
    for i in range(first // 8):
        start, size = struct.unpack_from('<II', blob, i * 8)
        if start == size == 3452816845:
            break
        result.append((start, size))
    assert len(result) == 10595
    return result

def main():
    intake = json.loads((REPORT / 'source-intake.json').read_text(encoding='utf-8'))
    source = Path(intake['iso']['path'])
    assert file_sha(source) == intake['iso']['sha256']
    resource = json.loads((REPORT / 'resource-build.json').read_text(encoding='utf-8'))
    stage = WORK / 'build/release'
    assets = WORK / 'build/patcher'
    for folder in (stage, assets):
        folder.mkdir(parents=True, exist_ok=True)
    delta, members = (bytearray(), [])
    for path, original_name, candidate_name in (('/PSP_GAME/SYSDIR/EBOOT.BIN', 'original/PSP_GAME/SYSDIR/EBOOT.BIN', 'build/native/EBOOT.BIN'), ('/PSP_GAME/USRDIR/data.dat', 'original/PSP_GAME/USRDIR/DATA.DAT', 'build/native/DATA.DAT')):
        original, candidate = ((WORK / original_name).read_bytes(), (WORK / candidate_name).read_bytes())
        assert len(original) == len(candidate)
        operations = []

        def copy(offset, size):
            if not size:
                return
            if operations and operations[-1][0] == 'C' and (operations[-1][1] + operations[-1][2] == offset):
                operations[-1][2] += size
            else:
                operations.append(['C', offset, size])

        def zero(size):
            if not size:
                return
            if operations and operations[-1][0] == 'Z':
                operations[-1][1] += size
            else:
                operations.append(['Z', size])

        def xor(offset, data):
            before = original[offset:offset + len(data)]
            assert len(before) == len(data)
            if before == data:
                copy(offset, len(data))
            else:
                operations.append(['X', offset, len(data), len(delta)])
                delta.extend((a ^ b for a, b in zip(before, data)))
        if path.endswith('EBOOT.BIN'):
            xor(0, candidate)
        else:
            before, after = (ranges(original), ranges(candidate))
            header_bytes = struct.unpack_from('<I', candidate)[0]
            xor(0, candidate[:header_bytes])
            cursor = header_bytes
            for i, ((old_start, old_size), (start, size)) in enumerate(zip(before, after)):
                if not start and (not size):
                    continue
                assert not any(candidate[cursor:start])
                zero(start - cursor)
                blob = candidate[start:start + size]
                if size == old_size and blob == original[old_start:old_start + old_size]:
                    copy(old_start, size)
                elif i == 16:
                    old_blob = original[old_start:old_start + old_size]
                    n = struct.unpack_from('<I', blob)[0]
                    assert n == 25
                    first = 4 + struct.unpack_from('<I', blob, 4)[0]
                    xor(old_start, blob[:first])
                    common_cursor = first
                    for j in range(n):
                        field = 4 + j * 4
                        part = field + struct.unpack_from('<I', blob, field)[0]
                        length = struct.unpack_from('<I', blob, 4 + n * 4 + j * 4)[0]
                        previous = field + struct.unpack_from('<I', old_blob, field)[0]
                        assert not any(blob[common_cursor:part])
                        zero(part - common_cursor)
                        if j >= 4:
                            assert blob[part:part + length] == old_blob[previous:previous + length]
                            copy(old_start + previous, length)
                        else:
                            xor(old_start + previous, blob[part:part + length])
                        common_cursor = part + length
                    assert common_cursor == len(blob)
                else:
                    assert i in (2, 355)
                    xor(old_start, blob)
                cursor = start + size
            prefix = resource['data_used_prefix']
            assert not any(candidate[cursor:prefix])
            zero(prefix - cursor)
            assert candidate[prefix:] == original[prefix:]
            copy(prefix, len(candidate) - prefix)
        digest, total = (hashlib.sha256(), 0)
        for op in operations:
            if op[0] == 'Z':
                data = bytes(op[1])
            elif op[0] == 'C':
                data = original[op[1]:op[1] + op[2]]
            else:
                data = bytes((a ^ b for a, b in zip(original[op[1]:op[1] + op[2]], delta[op[3]:op[3] + op[2]])))
            assert data == candidate[total:total + len(data)]
            digest.update(data)
            total += len(data)
        assert total == len(candidate) and digest.hexdigest() == sha(candidate)
        members.append({'path': path, 'source_size': len(original), 'source_sha256': sha(original), 'output_size': len(candidate), 'output_sha256': sha(candidate), 'operations': operations})
    source_files = []
    with source.open('rb') as stream:
        for row in intake['iso_members']:
            stream.seek(row['lba'] * 2048)
            digest = hashlib.sha256()
            remaining = row['bytes']
            while remaining:
                data = stream.read(min(remaining, 4 * 1024 * 1024))
                assert data
                digest.update(data)
                remaining -= len(data)
            source_files.append({'path': row['path'], 'size': row['bytes'], 'sha256': digest.hexdigest()})
    canonical = hashlib.sha256()
    changed = sorted(((next((row['lba'] * 2048 for row in intake['iso_members'] if row['path'].casefold() == m['path'].casefold())), m) for m in members))
    with source.open('rb') as stream:
        cursor = 0
        for start, member in changed + [(source.stat().st_size, None)]:
            left = start - cursor
            while left:
                data = stream.read(min(left, 4 * 1024 * 1024))
                assert data
                canonical.update(data)
                left -= len(data)
            if member:
                candidate_file = WORK / ('build/native/EBOOT.BIN' if member['path'].endswith('EBOOT.BIN') else 'build/native/DATA.DAT')
                with candidate_file.open('rb') as patched:
                    for data in iter(lambda: patched.read(4 * 1024 * 1024), b''):
                        canonical.update(data)
                stream.seek(member['output_size'], 1)
                cursor = start + member['output_size']
    manifest = {'format': 'solomon-native-member-copy-xor-v2', 'release': '20261206', 'disc_id': 'ULJM06202', 'source_files': source_files, 'patch_members': members, 'delta_sha256': sha(delta), 'canonical_source_size': source.stat().st_size, 'canonical_source_sha256': intake['iso']['sha256'], 'canonical_output_sha256': canonical.hexdigest(), 'runtime_tested': False}
    payload = assets / 'patch.srd'
    with zipfile.ZipFile(payload, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        archive.writestr('manifest.json', json.dumps(manifest, ensure_ascii=False, separators=(',', ':')))
        archive.writestr('delta.bin', delta)
    payload_hash = file_sha(payload)
    template = Path(_ptp_config.value('input_063f23a3ca')).read_text(encoding='utf-8')
    assert 'PAYLOAD_SHA256_TO_FILL' in template
    code = template.replace('地之章', '风之章').replace('ULJM06204', 'ULJM06202').replace('PAYLOAD_SHA256_TO_FILL', payload_hash)
    assert 'ULJM06204' not in code and 'v1.0.1' not in code
    (assets / 'patcher_app_wind.py').write_text(code, encoding='utf-8')
    (stage / '补丁工具源码.py').write_text(code, encoding='utf-8')
    shutil.copy2(payload, stage / 'patch.srd')
    shutil.copy2(Path(_ptp_config.value('input_489540961e')), stage / 'FONT_LICENSE.txt')
    shutil.copy2(WORK / 'donor/LICENSE', stage / 'TRANSLATION_LICENSE.txt')
    related_release = Path(_ptp_config.value('input_5fb186657f'))
    for name in ('PYCDLIB_LICENSE.txt', 'pycdlib_1.22.0_源代码.zip'):
        shutil.copy2(related_release / name, stage / name)
    font = json.loads((REPORT / 'font-build.json').read_text(encoding='utf-8'))
    public = {k: v for k, v in manifest.items() if k != 'patch_members'}
    public['patch_members'] = [{k: v for k, v in row.items() if k != 'operations'} for row in members]
    public.update(payload_sha256=payload_hash, payload_bytes=payload.stat().st_size, translated_messages=10690, shared_rows=192, font_family='Source Han Sans SC Medium500', font_repertoire=font['repertoire'], main_glyphs=font['main_glyphs'], font_missing_glyphs=0, main_common_cells_equal_to_earth=font['shared_glyphs_identical_to_earth'], halfwidth_atlas_equal_to_earth=True, full_human_proofread=False, images_translated=False, whole_iso_hash_is_acceptance_gate=False, original_preserved=True, compatibility='Same exact12 game-file contents; actual ISO extents resolved per input; source size/hash recorded only as reference.')
    (stage / 'release_manifest.json').write_text(json.dumps(public, ensure_ascii=False, indent=2), encoding='utf-8')
    provenance = {'game': "Solomon's Ring ～風の章～", 'disc_id': 'ULJM06202', 'source_iso_sha256': intake['iso']['sha256'], 'translation': {'archive_sha256': intake['donor']['sha256'], 'field': 'artificialtrans.machineTrans.rengong', 'declared_source': 'DeepSeek-V4.1-Flash unproofread machine translation, per supplied archive README', 'license': 'CC BY-NC-ND4.0', 'use': 'User-requested local private adaptation; no authorization to publish modified donor translations inferred', 'supplements': 'Shared/UI missing strings directly supplied/reviewed by current assistant; no translation API used', 'full_human_proofread': False}, 'font': json.loads(Path(_ptp_config.value('input_7a796a146a')).read_text(encoding='utf-8')), 'runtime_tested': False}
    (stage / '来源与许可说明.json').write_text(json.dumps(provenance, ensure_ascii=False, indent=2), encoding='utf-8')
    (stage / '使用说明.txt').write_text(f"{_ptp_config.value('text_data_c5ee1c99b2')}{font['repertoire']}{_ptp_config.value('text_data_e97f577dc0')}{manifest['canonical_source_sha256']}\n该参考原盘生成的汉化ISO SHA256\n{manifest['canonical_output_sha256']}{_ptp_config.value('text_data_a0bdb00bb1')}", encoding='utf-8-sig')
    (stage / '依赖与重建说明.txt').write_text(_ptp_config.value('text_data_e8075d7ddf'), encoding='utf-8-sig')
    save('release-build.json', {'stage': str(stage), 'assets': str(assets), 'payload_sha256': payload_hash, 'payload_size': payload.stat().st_size, 'canonical_output_sha256': canonical.hexdigest(), 'runtime_tested': False})
    print({'payload_bytes': payload.stat().st_size, 'payload_sha256': payload_hash, 'canonical_output_sha256': canonical.hexdigest()})
    progress('风之章成员相对差分已生成，工具按12个内部文件验版而非整盘大小/SHA；默认原名加_简体中文、保留原版，窗口无版本号。正在打包Windows工具与独立应用验证。')
if __name__ == '__main__':
    main()
