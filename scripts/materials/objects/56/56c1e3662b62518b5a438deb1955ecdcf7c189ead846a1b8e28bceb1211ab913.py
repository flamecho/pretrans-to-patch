"""Member-relative deltas allow identical file contents in different ISO dumps."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import hashlib
import json
import shutil
import struct
import sys
import zipfile
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_027f1c805b'))
sys.path.insert(0, str(WORK))
from verify_resources import archive
from native_probe import progress

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def main():
    intake = json.loads((REPORT / 'source-intake.json').read_text(encoding='utf-8'))
    source = Path(intake['iso']['path']).read_bytes()
    assert sha(source) == intake['iso']['sha256']
    stage, assets = (WORK / 'build/v1.0.1/release', WORK / 'build/v1.0.1/patcher')
    stage.mkdir(parents=True, exist_ok=True)
    assets.mkdir(parents=True, exist_ok=True)
    delta, patched_members = (bytearray(), [])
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
            if size:
                if operations and operations[-1][0] == 'Z':
                    operations[-1][1] += size
                else:
                    operations.append(['Z', size])

        def xor(offset, blob):
            source_part = original[offset:offset + len(blob)]
            assert len(source_part) == len(blob)
            if source_part == blob:
                copy(offset, len(blob))
            else:
                operations.append(['X', offset, len(blob), len(delta)])
                delta.extend((a ^ b for a, b in zip(source_part, blob)))
        if path.endswith('EBOOT.BIN'):
            xor(0, candidate)
        else:
            before, after = (archive(original), archive(candidate))
            xor(0, candidate[:116736])
            cursor = 116736
            for i, (start, size, blob) in enumerate(after):
                if not start and (not size):
                    continue
                assert not any(candidate[cursor:start])
                zero(start - cursor)
                old_start, old_size, old_blob = before[i]
                if blob == old_blob:
                    copy(old_start, size)
                elif i == 17:
                    n = struct.unpack_from('<I', blob)[0]
                    xor(old_start, blob[:224])
                    common_cursor = 224
                    for j in range(n):
                        field = 4 + j * 4
                        part_start = field + struct.unpack_from('<I', blob, field)[0]
                        part_size = struct.unpack_from('<I', blob, 4 + n * 4 + j * 4)[0]
                        old_part = field + struct.unpack_from('<I', old_blob, field)[0]
                        part = blob[part_start:part_start + part_size]
                        assert not any(blob[common_cursor:part_start])
                        zero(part_start - common_cursor)
                        if j >= 4:
                            assert part == old_blob[old_part:old_part + part_size]
                            copy(old_start + old_part, part_size)
                        else:
                            xor(old_start + old_part, part)
                        common_cursor = part_start + part_size
                    assert common_cursor == len(blob)
                else:
                    assert i in (2, 506)
                    xor(old_start, blob)
                cursor = start + size
            assert not any(candidate[cursor:246028288])
            zero(246028288 - cursor)
            assert candidate[246028288:] == original[246028288:]
            copy(246028288, len(candidate) - 246028288)
        result = bytearray()
        for op in operations:
            if op[0] == 'Z':
                result.extend(bytes(op[1]))
            elif op[0] == 'C':
                result.extend(original[op[1]:op[1] + op[2]])
            else:
                result.extend((a ^ b for a, b in zip(original[op[1]:op[1] + op[2]], delta[op[3]:op[3] + op[2]])))
        assert result == candidate
        patched_members.append({'path': path, 'source_size': len(original), 'source_sha256': sha(original), 'output_size': len(candidate), 'output_sha256': sha(candidate), 'operations': operations})
    source_files = [{'path': r['path'], 'size': r['bytes'], 'sha256': sha(source[r['lba'] * 2048:r['lba'] * 2048 + r['bytes']])} for r in intake['iso_members']]
    canonical = bytearray(source)
    for member in patched_members:
        row = next((r for r in intake['iso_members'] if r['path'] == member['path']))
        blob = (WORK / ('build/native/EBOOT.BIN' if member['path'].endswith('EBOOT.BIN') else 'build/native/DATA.DAT')).read_bytes()
        canonical[row['lba'] * 2048:row['lba'] * 2048 + len(blob)] = blob
    manifest = {'format': 'solomon-native-member-copy-xor-v2', 'version': '1.0.1', 'disc_id': 'ULJM06204', 'source_files': source_files, 'patch_members': patched_members, 'delta_sha256': sha(delta), 'canonical_source_size': len(source), 'canonical_source_sha256': sha(source), 'canonical_output_sha256': sha(canonical), 'runtime_tested': False}
    payload = assets / 'patch.srd'
    with zipfile.ZipFile(payload, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as package:
        package.writestr('manifest.json', json.dumps(manifest, ensure_ascii=False, separators=(',', ':')))
        package.writestr('delta.bin', delta)
    payload_hash = sha(payload.read_bytes())
    source_code = (WORK / 'patcher_app_v101.py').read_text(encoding='utf-8').replace('PAYLOAD_SHA256_TO_FILL', payload_hash)
    (assets / 'patcher_app_v101.py').write_text(source_code, encoding='utf-8')
    (stage / '补丁工具源码.py').write_text(source_code, encoding='utf-8')
    shutil.copy2(payload, stage / 'patch.srd')
    old_stage = WORK / 'build/release'
    for name in ('FONT_LICENSE.txt', 'TRANSLATION_LICENSE.txt', '来源与许可说明.json'):
        shutil.copy2(old_stage / name, stage / name)
    public = {k: v for k, v in manifest.items() if k not in ('patch_members',)}
    public['patch_members'] = [{k: v for k, v in m.items() if k != 'operations'} for m in patched_members]
    public.update(payload_sha256=payload_hash, payload_bytes=payload.stat().st_size, translated_release_messages=11844, shared_table_rows=214, full_human_proofread=False, images_translated=False, glyph_repertoire=2444, font_missing_glyphs=0, original_iso_modified=False, compatibility='Exact per-file contents, ISO extents resolved from current input; whole-ISO size/hash not used as acceptance gate.')
    (stage / 'release_manifest.json').write_text(json.dumps(public, ensure_ascii=False, indent=2), encoding='utf-8')
    (stage / '使用说明.txt').write_text(f"{_ptp_config.value('text_data_d880ed4885')}{manifest['canonical_source_sha256']}\n该参考原盘生成的汉化ISO SHA-256：\n{manifest['canonical_output_sha256']}{_ptp_config.value('text_data_927d2843dc')}", encoding='utf-8-sig')
    print({'payload_bytes': payload.stat().st_size, 'canonical_output_sha256': manifest['canonical_output_sha256']})
    progress('v1.0.1成员相对差分已生成：按12个原版文件校验内容，读取输入ISO实际LBA后修改两处；取消整盘大小/SHA准入，保留每个dump原有布局。译文冻结不变。')
if __name__ == '__main__':
    main()
