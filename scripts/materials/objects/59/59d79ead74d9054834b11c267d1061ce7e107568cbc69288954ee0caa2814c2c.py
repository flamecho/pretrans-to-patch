"""Member-relative patch-only release. Game images/assets are not distributed."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
from datetime import datetime
import hashlib
import json
import shutil
import struct
import zipfile
from resume_intake import WORK, REPORT, save, progress

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def file_sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def ranges(blob):
    assert struct.unpack_from('<I', blob)[0] == 86016
    rows = []
    for i in range(86016 // 8):
        start, size = struct.unpack_from('<II', blob, i * 8)
        if start == size == 3452816845:
            break
        assert start + size <= len(blob)
        rows.append((start, size))
    assert len(rows) == 10723
    return rows

def main():
    intake = json.loads((REPORT / 'source-intake.json').read_text(encoding='utf-8'))
    resources = json.loads((REPORT / 'resource-build.json').read_text(encoding='utf-8'))
    source = Path(intake['iso']['path'])
    assert file_sha(source) == intake['iso']['sha256']
    stage, assets = (WORK / 'build/release', WORK / 'build/patcher')
    stage.mkdir(parents=True, exist_ok=True)
    assets.mkdir(parents=True, exist_ok=True)
    delta, members = (bytearray(), [])
    for path, oldname, newname in (('/PSP_GAME/SYSDIR/EBOOT.BIN', 'original/PSP_GAME/SYSDIR/EBOOT.BIN', 'build/native/EBOOT.BIN'), ('/PSP_GAME/USRDIR/data.dat', 'original/PSP_GAME/USRDIR/DATA.DAT', 'build/native/DATA.DAT')):
        old, new = ((WORK / oldname).read_bytes(), (WORK / newname).read_bytes())
        assert len(old) == len(new)
        ops = []

        def copy(offset, size):
            if not size:
                return
            assert offset + size <= len(old)
            if ops and ops[-1][0] == 'C' and (ops[-1][1] + ops[-1][2] == offset):
                ops[-1][2] += size
            else:
                ops.append(['C', offset, size])

        def zero(size):
            if not size:
                return
            if ops and ops[-1][0] == 'Z':
                ops[-1][1] += size
            else:
                ops.append(['Z', size])

        def xor(offset, blob):
            before = old[offset:offset + len(blob)]
            assert len(before) == len(blob)
            if before == blob:
                copy(offset, len(blob))
            else:
                ops.append(['X', offset, len(blob), len(delta)])
                delta.extend((a ^ b for a, b in zip(before, blob)))
        if path.endswith('EBOOT.BIN'):
            xor(0, new)
        else:
            before, after = (ranges(old), ranges(new))
            xor(0, new[:86016])
            cursor = 86016
            for index, ((oldstart, oldsize), (start, size)) in enumerate(zip(before, after)):
                if not start and (not size):
                    continue
                if start < cursor:
                    assert index == 131 and start == after[127][0] and (size == after[127][1])
                    assert start + size <= cursor
                    assert new[start:start + size] == old[oldstart:oldstart + oldsize]
                    assert old[oldstart:oldstart + oldsize] == old[before[127][0]:before[127][0] + before[127][1]]
                    continue
                assert start >= cursor, (index, start, cursor)
                gap = new[cursor:start]
                if any(gap):
                    xor(cursor, gap)
                else:
                    zero(len(gap))
                blob = new[start:start + size]
                original = old[oldstart:oldstart + oldsize]
                if blob == original:
                    copy(oldstart, size)
                elif index == 1:
                    main = (WORK / 'build/font/main.tx').read_bytes()
                    half = (WORK / 'build/font/ascii.tx').read_bytes()
                    table = (WORK / 'build/font/jis-unicode.bin').read_bytes()
                    assert blob[:131072] == table
                    assert blob[131072:131072 + len(main)] == main
                    assert blob[131072 + len(main):oldsize] == original[131072 + len(main):]
                    xor(oldstart, table)
                    xor(oldstart + 131072, main)
                    copy(oldstart + 131072 + len(main), oldsize - 131072 - len(main))
                    cursor1 = oldsize
                    relocated = []
                    for oldoff, length, data in ((524544, 15616, half), (540160, 11456, original[540160:551616]), (551616, 131776, original[551616:683392])):
                        assert len(data) == length
                        hits = []
                        at = blob.find(data, oldsize)
                        while at >= 0:
                            hits.append(at)
                            at = blob.find(data, at + 1)
                        assert len(hits) == 1, (oldoff, hits)
                        relocated.append((hits[0], oldoff, length, data))
                    for at, oldoff, length, data in sorted(relocated):
                        assert at >= cursor1
                        gap = blob[cursor1:at]
                        assert not any(gap)
                        zero(len(gap))
                        xor(oldstart + oldoff, data)
                        cursor1 = at + length
                    tail = blob[cursor1:]
                    xor(oldstart, tail)
                else:
                    assert index == 332, (index, 'unexpected modified member')
                    xor(oldstart, blob)
                cursor = start + size
            prefix = resources['data_used_prefix']
            assert prefix >= cursor and new[prefix:] == old[prefix:]
            gap = new[cursor:prefix]
            if any(gap):
                xor(cursor, gap)
            else:
                zero(len(gap))
            copy(prefix, len(new) - prefix)
        total = 0
        digest = hashlib.sha256()
        for op in ops:
            if op[0] == 'C':
                data = old[op[1]:op[1] + op[2]]
            elif op[0] == 'Z':
                data = bytes(op[1])
            else:
                data = bytes((a ^ b for a, b in zip(old[op[1]:op[1] + op[2]], delta[op[3]:op[3] + op[2]])))
            assert data == new[total:total + len(data)], (path, total, op)
            total += len(data)
            digest.update(data)
        assert total == len(new) and digest.hexdigest() == sha(new)
        members.append({'path': path, 'source_size': len(old), 'source_sha256': sha(old), 'output_size': len(new), 'output_sha256': sha(new), 'operations': ops})
    sourcefiles = []
    with source.open('rb') as stream:
        for r in intake['iso_members']:
            stream.seek(r['lba'] * 2048)
            digest = hashlib.sha256()
            left = r['bytes']
            while left:
                b = stream.read(min(left, 4 * 1024 * 1024))
                assert b
                digest.update(b)
                left -= len(b)
            sourcefiles.append({'path': r['path'], 'size': r['bytes'], 'sha256': digest.hexdigest()})
    changed = sorted(((next((r['lba'] * 2048 for r in intake['iso_members'] if r['path'].casefold() == m['path'].casefold())), m) for m in members))
    canonical = hashlib.sha256()
    with source.open('rb') as stream:
        cursor = 0
        for start, m in changed + [(source.stat().st_size, None)]:
            left = start - cursor
            while left:
                b = stream.read(min(left, 4 * 1024 * 1024))
                assert b
                canonical.update(b)
                left -= len(b)
            if m:
                f = WORK / ('build/native/EBOOT.BIN' if m['path'].endswith('EBOOT.BIN') else 'build/native/DATA.DAT')
                with f.open('rb') as patched:
                    for b in iter(lambda: patched.read(4 * 1024 * 1024), b''):
                        canonical.update(b)
                stream.seek(m['output_size'], 1)
                cursor = start + m['output_size']
    manifest = {'format': 'solomon-native-member-copy-xor-v2', 'release': '20261207', 'disc_id': 'ULJM06200', 'source_files': sourcefiles, 'patch_members': members, 'delta_sha256': sha(delta), 'canonical_source_size': source.stat().st_size, 'canonical_source_sha256': intake['iso']['sha256'], 'canonical_output_sha256': canonical.hexdigest(), 'runtime_tested': False}
    payload = assets / 'patch.srd'
    with zipfile.ZipFile(payload, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr('manifest.json', json.dumps(manifest, ensure_ascii=False, separators=(',', ':')))
        z.writestr('delta.bin', delta)
    payloadhash = file_sha(payload)
    template = Path(_ptp_config.value('input_944fc12396')).read_text(encoding='utf-8')
    assert 'PAYLOAD_SHA256_TO_FILL' in template
    app = template.replace('地之章', '火之章').replace('ULJM06204', 'ULJM06200').replace('PAYLOAD_SHA256_TO_FILL', payloadhash)
    assert 'ULJM06204' not in app and 'v1.0.1' not in app
    (assets / 'patcher_app_fire.py').write_text(app, encoding='utf-8')
    (stage / '补丁工具源码.py').write_text(app, encoding='utf-8')
    shutil.copy2(payload, stage / 'patch.srd')
    fontdir = Path(_ptp_config.value('input_d1f66e5904'))
    shutil.copy2(fontdir / 'LICENSE.txt', stage / 'FONT_LICENSE.txt')
    shutil.copy2(WORK / 'donor/LICENSE', stage / 'TRANSLATION_LICENSE.txt')
    deps = Path(_ptp_config.value('input_169ba81c6d'))
    for name in ('PYCDLIB_LICENSE.txt', 'pycdlib_1.22.0_源代码.zip'):
        shutil.copy2(deps / name, stage / name)
    font = json.loads((REPORT / 'font-build.json').read_text(encoding='utf-8'))
    public = {k: v for k, v in manifest.items() if k != 'patch_members'}
    public['patch_members'] = [{k: v for k, v in m.items() if k != 'operations'} for m in members]
    public.update(payload_sha256=payloadhash, payload_bytes=payload.stat().st_size, translated_messages=11749, compiled_ui_rows=140, font_family='Source Han Sans SC Medium500', font_repertoire=font['repertoire'], main_glyphs=font['main_glyphs'], font_missing_glyphs=0, main_common_cells_equal_to_earth=font['shared_glyphs_identical_to_earth'], halfwidth_atlas_equal_to_earth=True, full_human_proofread=False, images_translated=False, whole_iso_hash_is_acceptance_gate=False, original_preserved=True, compatibility=f'Same exact {len(sourcefiles)} game-file contents; actual extents read per input. Whole ISO size/hash are reference values only.')
    (stage / 'release_manifest.json').write_text(json.dumps(public, ensure_ascii=False, indent=2), encoding='utf-8')
    provenance = {'game': "Solomon's Ring ～火の章～", 'disc_id': 'ULJM06200', 'source_iso_sha256': intake['iso']['sha256'], 'translation': {'archive_sha256': intake['donor']['sha256'], 'field': 'artificialtrans.machineTrans.rengong', 'declared_source': 'Unproofread DeepSeek-V4.1-Flash machine translation, per supplied README', 'license': 'CC BY-NC-ND4.0', 'use': 'User-requested local private adaptation; no authorization to publish modified donor translations inferred', 'supplements': 'Direct assistant UI supplements and reviewed corrections; no external translation APIs', 'full_human_proofread': False}, 'font': json.loads((fontdir / 'provenance.json').read_text(encoding='utf-8')), 'runtime_tested': False}
    (stage / '来源与许可说明.json').write_text(json.dumps(provenance, ensure_ascii=False, indent=2), encoding='utf-8')
    (stage / '使用说明.txt').write_text(f"{_ptp_config.value('text_data_cf403a3799')}{len(sourcefiles)}{_ptp_config.value('text_data_be7353bbb1')}{font['repertoire']}{_ptp_config.value('text_data_812a864df0')}{manifest['canonical_source_sha256']}\n对应参考原盘的汉化ISO SHA256\n{manifest['canonical_output_sha256']}{_ptp_config.value('text_data_55f6c3511d')}", encoding='utf-8-sig')
    (stage / '依赖与重建说明.txt').write_text(_ptp_config.value('text_data_6c4f1812e0'), encoding='utf-8-sig')
    save('release-build.json', {'stage': str(stage), 'assets': str(assets), 'payload_sha256': payloadhash, 'payload_size': payload.stat().st_size, 'canonical_output_sha256': canonical.hexdigest(), 'runtime_tested': False})
    progress(f'火之章原生成员相对差分已生成：{payload.stat().st_size}字节；复用未改图像字节，不包含完整游戏；补丁工具默认原名加_简体中文、保留原版，标题无版本号。继续Windows打包及独立应用验证。')
    print({'payload_bytes': payload.stat().st_size, 'payload_sha256': payloadhash, 'source_files': len(sourcefiles)})
if __name__ == '__main__':
    main()
