"""Build only original-dependent XOR/COPY recipes, never a complete game."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import hashlib
import json
import shutil
import struct
import sys
import zipfile
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_a831260d57'))
sys.path.insert(0, str(WORK))
from verify_resources import archive
from native_probe import progress

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def main():
    intake = json.loads((REPORT / 'source-intake.json').read_text(encoding='utf-8'))
    source_path = Path(intake['iso']['path'])
    source = source_path.read_bytes()
    assert sha(source) == intake['iso']['sha256']
    stage = WORK / 'build/release'
    assets = WORK / 'build/patcher'
    stage.mkdir(parents=True, exist_ok=True)
    assets.mkdir(parents=True, exist_ok=True)
    operations, delta = ([], bytearray())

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
        original = source[offset:offset + len(blob)]
        assert len(original) == len(blob)
        if original == blob:
            copy(offset, len(blob))
            return
        operations.append(['X', offset, len(blob), len(delta)])
        delta.extend((a ^ b for a, b in zip(original, blob)))
    eboot_offset, data_offset = (544 * 2048, 53680 * 2048)
    eboot = (WORK / 'build/native/EBOOT.BIN').read_bytes()
    data = (WORK / 'build/native/DATA.DAT').read_bytes()
    original_data = source[data_offset:data_offset + len(data)]
    original_entries, entries = (archive(original_data), archive(data))
    copy(0, eboot_offset)
    xor(eboot_offset, eboot)
    copy(eboot_offset + len(eboot), data_offset - eboot_offset - len(eboot))
    xor(data_offset, data[:116736])
    cursor = 116736
    for i, (start, size, blob) in enumerate(entries):
        if (start, size) == (0, 0):
            continue
        assert not any(data[cursor:start])
        zero(start - cursor)
        old_start, old_size, old_blob = original_entries[i]
        if blob == old_blob:
            copy(data_offset + old_start, size)
        elif i == 17:
            n = struct.unpack_from('<I', blob)[0]
            old_base = data_offset + old_start
            xor(old_base, blob[:224])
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
                    copy(old_base + old_part, part_size)
                else:
                    xor(old_base + old_part, part)
                common_cursor = part_start + part_size
            assert common_cursor == len(blob)
        else:
            assert i in (2, 506)
            xor(data_offset + old_start, blob)
        cursor = start + size
    assert cursor <= 246028288
    assert not any(data[cursor:246028288])
    zero(246028288 - cursor)
    assert data[246028288:] == original_data[246028288:]
    copy(data_offset + 246028288, len(data) - 246028288)
    copy(data_offset + len(data), len(source) - data_offset - len(data))
    digest, reconstructed, boundaries = (hashlib.sha256(), 0, [])
    for op in operations:
        if op[0] == 'Z':
            raw = bytes(op[1])
        else:
            raw = source[op[1]:op[1] + op[2]]
            if op[0] == 'X':
                raw = bytes((a ^ b for a, b in zip(raw, delta[op[3]:op[3] + op[2]])))
        output_start = reconstructed
        reconstructed += len(raw)
        digest.update(raw)
        boundaries.append((output_start, reconstructed, raw))
    assert reconstructed == len(source)

    def reconstructed_slice(start, size):
        end = start + size
        return b''.join((raw[max(start - a, 0):min(end, b) - a] for a, b, raw in boundaries if b > start and a < end))
    assert reconstructed_slice(data_offset, len(data)) == data
    assert reconstructed_slice(eboot_offset, len(eboot)) == eboot
    manifest = {'format': 'solomon-native-iso-copy-xor-v1', 'version': '1.0.0', 'disc_id': 'ULJM06204', 'source_size': len(source), 'source_sha256': sha(source), 'output_size': len(source), 'output_sha256': digest.hexdigest(), 'delta_sha256': sha(delta), 'operations': operations, 'approved_regions': [{'id': 'EBOOT.BIN', 'offset': eboot_offset, 'size': len(eboot), 'sha256': sha(eboot)}, {'id': 'data.dat', 'offset': data_offset, 'size': len(data), 'sha256': sha(data)}], 'runtime_tested': False}
    payload = assets / 'patch.srd'
    with zipfile.ZipFile(payload, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as package:
        package.writestr('manifest.json', json.dumps(manifest, ensure_ascii=False, separators=(',', ':')))
        package.writestr('delta.bin', delta)
    payload_hash = sha(payload.read_bytes())
    app_source = (WORK / 'patcher_app.py').read_text(encoding='utf-8').replace('PAYLOAD_SHA256_TO_FILL', payload_hash)
    (assets / 'patcher_app.py').write_text(app_source, encoding='utf-8')
    (stage / '补丁工具源码.py').write_text(app_source, encoding='utf-8')
    shutil.copy2(payload, stage / 'patch.srd')
    font_dir = Path(_ptp_config.value('input_385daf6af2'))
    shutil.copy2(font_dir / 'LICENSE.txt', stage / 'FONT_LICENSE.txt')
    shutil.copy2(WORK / 'donor/LICENSE', stage / 'TRANSLATION_LICENSE.txt')
    provenance = {'translation_archive': intake['donor'], 'donor_declared_source': 'DeepSeek-V4.1-Flash unproofread machine translation; rengong is a field key, not proof of human authorship.', 'donor_license': 'CC BY-NC-ND 4.0; original license retained verbatim.', 'direct_work': '214 shared-table rows supplemented/reviewed directly by the current assistant; default-name markers restored; documented grandfather/great-grandfather corrections. No translation service/API called. Main scenario has not received complete human proofreading.', 'font': json.loads((font_dir / 'provenance.json').read_text(encoding='utf-8')), 'font_used': 'Source Han Sans SC Medium 500, approved B preview v2; full main sample masks identical.', 'images': 'Image-contained text excluded as requested; original image members preserved.', 'runtime_tested': False}
    (stage / '来源与许可说明.json').write_text(json.dumps(provenance, ensure_ascii=False, indent=2), encoding='utf-8')
    public = {k: v for k, v in manifest.items() if k != 'operations'}
    public.update({'payload_sha256': payload_hash, 'operation_count': len(operations), 'delta_uncompressed_bytes': len(delta), 'payload_bytes': payload.stat().st_size, 'translated_release_messages': 11844, 'shared_table_rows': 214, 'glyph_repertoire': 2444, 'font_missing_glyphs': 0, 'translation_provenance': provenance['donor_declared_source'], 'full_human_proofread': False, 'images_translated': False, 'original_iso_modified': False})
    (stage / 'release_manifest.json').write_text(json.dumps(public, ensure_ascii=False, indent=2), encoding='utf-8')
    (REPORT / 'fixed-layout-manifest.json').write_text(json.dumps({'source_sha256': manifest['source_sha256'], 'regions': manifest['approved_regions']}, indent=2), encoding='utf-8')
    (stage / '使用说明.txt').write_text(f"{_ptp_config.value('text_data_2c2efac818')}{manifest['source_sha256']}{_ptp_config.value('text_data_da11fb63ba')}{manifest['output_sha256']}\n\n恢复方法：直接改用保留的日版 ISO；原版没有被修改，无需回滚原盘。\n", encoding='utf-8-sig')
    print({'payload': str(payload), 'payload_bytes': payload.stat().st_size, 'xor_bytes': len(delta), 'operations': len(operations), 'output_sha256': manifest['output_sha256']})
    progress(f'原盘锁定差分已生成：{len(operations)}条COPY/XOR/零填充指令，差分包{payload.stat().st_size}字节；已按指令重建并对上候选资源，待Windows工具封装与最终包应用验证。')
if __name__ == '__main__':
    main()
