from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import hashlib
import json
import struct
import zipfile
from pathlib import Path
ROOT = Path(_ptp_config.value('input_db7739b021'))
WORK = ROOT / _ptp_config.value('input_d32197f39f')
REPORT_DIR = ROOT / '解析报告' / '[NS-JP]Le Mirage Mystique_补译排版_20261203'
FONT_DIR = ROOT / '_shared' / 'fonts' / '霞鹜新致宋'
PATCH_DIR = Path(_ptp_config.value('input_356b5787da'))
SOURCE_ZIP = PATCH_DIR / '[NS-JP]Le Mirage Mystique_v1.0.1_简体中文补丁_霞鹜文楷_20261122.zip'
OUTPUT_ZIP = PATCH_DIR / '[NS-JP]Le Mirage Mystique_v1.0.2_简体中文补丁_霞鹜文楷_20261204.zip'
CANDIDATE_ZIP = REPORT_DIR / 'LeMirageMystique_v1.0.2_candidate_20261204.zip'
EXPECTED_SOURCE_SHA256 = '4d39b37487e60abf92f70f4c5d9f74edb996086001d833fa8933ff39e513d665'
FONT_MEMBER = 'atmosphere/contents/0100E81024F40000/romfs/Data/StreamingAssets/font/font_jp'
MANIFEST_MEMBER = 'SHA256SUMS.txt'
OLD_FONT_LICENSE_MEMBER = '霞鹜文楷_OFL.txt'
DERIVED_FONT = WORK / '_build_font_rev_20261204' / 'font_jp'
SOURCE_TTF = FONT_DIR / 'LXGWNeoZhiSongScreen.ttf'
IPA_LICENSE = FONT_DIR / 'LICENSE.md'
BAKER = WORK / 'audit' / 'bake_lxgw_screen_sdf.py'
READBACK_REPORT = REPORT_DIR / '字体制作回读_20261204.json'
PREVIEW = REPORT_DIR / '回读字库十字对比_20261204.png'
DOC_LICENSE = 'docs/font-source/LICENSE_IPA_Font_License_v1.0.md'
DOC_SOURCE_FONT = 'docs/font-source/LXGWNeoZhiSongScreen.ttf'
DOC_BUILDER = 'docs/font-source/sdf_font_builder.py'
DOC_README = 'docs/FONT_SOURCE_AND_LICENSE.md'
DOC_REQUIREMENTS = 'docs/font-source/BUILD_REQUIREMENTS.txt'

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as file:
        for block in iter(lambda: file.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()

def read_central_records(file_path: Path) -> tuple[dict[str, bytes], list[str], bytes, int]:
    """Return exact central-directory entries keyed by decoded member name."""
    with zipfile.ZipFile(file_path, 'r') as archive, file_path.open('rb') as raw:
        if archive.testzip() is not None:
            raise ValueError(f'input ZIP has a CRC failure: {file_path}')
        raw.seek(0, 2)
        total_size = raw.tell()
        if not archive.infolist() or min((x.header_offset for x in archive.infolist())) != 0:
            raise ValueError('ZIP self-extracting prefixes are unsupported')
        names_by_offset = {info.header_offset: info.filename for info in archive.infolist()}
        raw.seek(archive.start_dir)
        position = archive.start_dir
        records: dict[str, bytes] = {}
        order: list[str] = []
        for _ in archive.infolist():
            raw.seek(position)
            header = raw.read(46)
            if len(header) != 46 or header[:4] != b'PK\x01\x02':
                raise ValueError(f'invalid central-directory entry at {position}')
            values = struct.unpack('<4s6H3I5H2I', header)
            local_offset = values[16]
            if local_offset == 4294967295:
                raise ValueError('ZIP64 local offsets are unsupported')
            member = names_by_offset.get(local_offset)
            if member is None:
                raise ValueError(f'central entry points to unknown local record: {local_offset}')
            name_length, extra_length, comment_length = values[10:13]
            remainder = raw.read(name_length + extra_length + comment_length)
            if len(remainder) != name_length + extra_length + comment_length:
                raise ValueError('truncated central-directory entry')
            if member in records:
                raise ValueError(f'duplicate ZIP member: {member}')
            records[member] = header + remainder
            order.append(member)
            position += 46 + name_length + extra_length + comment_length
        if len(records) != len(archive.infolist()):
            raise ValueError('ZIP central-directory count mismatch')
        comment = archive.comment
        return (records, order, comment, archive.start_dir)

def copy_local_record(source_file, start: int, end: int) -> bytes:
    if end < start:
        raise ValueError('invalid local-record extent')
    source_file.seek(start)
    data = source_file.read(end - start)
    if len(data) != end - start:
        raise ValueError('truncated local ZIP record')
    if not data.startswith(b'PK\x03\x04'):
        raise ValueError(f'invalid local-file header at {start}')
    return data

def central_with_offset(record: bytes, local_offset: int) -> bytes:
    if len(record) < 46 or record[:4] != b'PK\x01\x02':
        raise ValueError('invalid central-directory record')
    if local_offset >= 4294967295:
        raise ValueError('ZIP64 local offsets are unsupported')
    output = bytearray(record)
    if struct.unpack_from('<I', output, 42)[0] == 4294967295:
        raise ValueError('ZIP64 central-directory entry is unsupported')
    struct.pack_into('<I', output, 42, local_offset)
    return bytes(output)

def compressed_payload(archive: zipfile.ZipFile, info: zipfile.ZipInfo) -> bytes:
    with archive.open(info, 'r') as member:
        source = archive.fp
        if source is None:
            raise ValueError('ZIP file handle is closed')
        source.seek(info.header_offset)
        local = source.read(30)
        if len(local) != 30 or local[:4] != b'PK\x03\x04':
            raise ValueError(f'bad local header: {info.filename}')
        name_length, extra_length = struct.unpack_from('<HH', local, 26)
        start = info.header_offset + 30 + name_length + extra_length
        source.seek(start)
        data = source.read(info.compress_size)
        if len(data) != info.compress_size:
            raise ValueError(f'short compressed payload: {info.filename}')
        while member.read(1024 * 1024):
            pass
        return data

def make_readme(font_sha256: str, original_zip_name: str) -> bytes:
    text = f"{_ptp_config.value('text_data_f2c9ad2cde')}{font_sha256}{_ptp_config.value('text_data_057a799c8e')}{original_zip_name}{_ptp_config.value('text_data_9cd19e5c64')}{original_zip_name}，没有在此字体版本中修改。\n"
    return text.encode('utf-8')

def main() -> None:
    if OUTPUT_ZIP.exists():
        raise FileExistsError(f'refusing to overwrite release: {OUTPUT_ZIP}')
    if not all((path.is_file() for path in (SOURCE_ZIP, DERIVED_FONT, SOURCE_TTF, IPA_LICENSE, BAKER))):
        raise FileNotFoundError('a release source, font, license, builder, or output font is missing')
    if sha256_file(SOURCE_ZIP) != EXPECTED_SOURCE_SHA256:
        raise ValueError('the v1.0.1 baseline ZIP hash changed')
    source_font_sha256 = sha256_file(SOURCE_TTF)
    expected_font_sha256 = 'a3820cf39ce6aad860088e7f127ab777acb4127bc06410a1b819f438fb7a5b63'
    if source_font_sha256 != expected_font_sha256:
        raise ValueError('the selected official Screen TTF hash changed')
    if json.loads(READBACK_REPORT.read_text(encoding='utf-8'))['result'] != 'ok':
        raise ValueError('font bake did not pass independent readback')
    with zipfile.ZipFile(SOURCE_ZIP, 'r') as source:
        infos = source.infolist()
        name_map = {info.filename: info for info in infos}
        if len(name_map) != len(infos):
            raise ValueError('baseline ZIP has duplicate file names')
        if FONT_MEMBER not in name_map or MANIFEST_MEMBER not in name_map:
            raise ValueError('baseline ZIP is missing the runtime font or manifest')
        if OLD_FONT_LICENSE_MEMBER not in name_map:
            raise ValueError('expected prior font license is missing from baseline')
        runtime_names = sorted((info.filename for info in infos if not info.is_dir() and info.filename.startswith('atmosphere/')))
        replacement_data = DERIVED_FONT.read_bytes()
        if sha256(replacement_data) != json.loads(READBACK_REPORT.read_text(encoding='utf-8'))['output_sha256']:
            raise ValueError('built font hash disagrees with the readback report')
        payload_hashes: dict[str, str] = {}
        for member in runtime_names:
            data = replacement_data if member == FONT_MEMBER else source.read(member)
            payload_hashes[member] = sha256(data)
        manifest_data = ''.join((f'{payload_hashes[member]}  {member}\n' for member in runtime_names)).encode('utf-8')
        docs = {DOC_LICENSE: IPA_LICENSE.read_bytes(), DOC_SOURCE_FONT: SOURCE_TTF.read_bytes(), DOC_BUILDER: BAKER.read_bytes(), DOC_REQUIREMENTS: 'Python 3.13\nUnityPy==1.25.4\nnumpy==2.5.5\nPillow==13.0.0\nscipy==1.18.1\nfonttools==4.69.1\n'.encode('utf-8'), DOC_README: make_readme(source_font_sha256, SOURCE_ZIP.name)}
        tmp_replacements = REPORT_DIR / 'font_revision_replacements_20261204.zip'
        if tmp_replacements.exists():
            tmp_replacements.unlink()
        with zipfile.ZipFile(tmp_replacements, 'w') as added:
            original_info = name_map[FONT_MEMBER]
            for member, data in {FONT_MEMBER: replacement_data, MANIFEST_MEMBER: manifest_data}.items():
                info = zipfile.ZipInfo(member, original_info.date_time)
                info.compress_type = original_info.compress_type
                info.external_attr = original_info.external_attr
                info.create_system = original_info.create_system
                added.writestr(info, data, compresslevel=9)
            for member, data in docs.items():
                info = zipfile.ZipInfo(member, (2026, 12, 4, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.create_system = 3
                info.external_attr = 33188 << 16
                added.writestr(info, data, compresslevel=9)
    with zipfile.ZipFile(SOURCE_ZIP, 'r') as source, zipfile.ZipFile(tmp_replacements, 'r') as added:
        original_infos = source.infolist()
        original_map = {info.filename: info for info in original_infos}
        added_infos = added.infolist()
        added_map = {info.filename: info for info in added_infos}
        replacements = set(added_map)
        if FONT_MEMBER not in replacements or MANIFEST_MEMBER not in replacements:
            raise ValueError('replacement ZIP is incomplete')
        if OLD_FONT_LICENSE_MEMBER in replacements:
            raise ValueError('old font-license member must be removed')
        old_central, old_order, archive_comment, original_cd_start = read_central_records(SOURCE_ZIP)
        new_central, new_order, _, new_cd_start = read_central_records(tmp_replacements)
        if set(old_central) != set(original_map):
            raise ValueError('original central-directory member map mismatch')
        if set(new_central) != set(added_map):
            raise ValueError('replacement central-directory member map mismatch')
        original_by_offset = sorted(original_infos, key=lambda item: item.header_offset)
        original_ranges: dict[str, tuple[int, int]] = {}
        for index, info in enumerate(original_by_offset):
            end = original_by_offset[index + 1].header_offset if index + 1 < len(original_by_offset) else original_cd_start
            original_ranges[info.filename] = (info.header_offset, end)
        replacement_by_offset = sorted(added_infos, key=lambda item: item.header_offset)
        replacement_ranges: dict[str, tuple[int, int]] = {}
        for index, info in enumerate(replacement_by_offset):
            end = replacement_by_offset[index + 1].header_offset if index + 1 < len(replacement_by_offset) else new_cd_start
            replacement_ranges[info.filename] = (info.header_offset, end)
        local_records: list[tuple[str, Path, tuple[int, int]]] = []
        central_records: list[tuple[str, bytes]] = []
        for member in old_order:
            if member == OLD_FONT_LICENSE_MEMBER:
                continue
            if member in replacements:
                local_records.append((member, tmp_replacements, replacement_ranges[member]))
                central_records.append((member, new_central[member]))
            else:
                local_records.append((member, SOURCE_ZIP, original_ranges[member]))
                central_records.append((member, old_central[member]))
        for member in new_order:
            if member not in replacements or member in {FONT_MEMBER, MANIFEST_MEMBER}:
                continue
            local_records.append((member, tmp_replacements, replacement_ranges[member]))
            central_records.append((member, new_central[member]))
        OUTPUT_ZIP.parent.mkdir(parents=True, exist_ok=True)
        with CANDIDATE_ZIP.open('xb') as output, SOURCE_ZIP.open('rb') as source_raw, tmp_replacements.open('rb') as added_raw:
            offset_by_name: dict[str, int] = {}
            for member, origin, extent in local_records:
                offset_by_name[member] = output.tell()
                raw = source_raw if origin == SOURCE_ZIP else added_raw
                output.write(copy_local_record(raw, *extent))
            central_start = output.tell()
            for member, record in central_records:
                output.write(central_with_offset(record, offset_by_name[member]))
            central_size = output.tell() - central_start
            member_count = len(central_records)
            if member_count >= 65535 or central_start >= 4294967295 or central_size >= 4294967295:
                raise ValueError('ZIP64 output is not supported by this packager')
            output.write(struct.pack('<4s4H2LH', b'PK\x05\x06', 0, 0, member_count, member_count, central_size, central_start, len(archive_comment)))
            output.write(archive_comment)
    with zipfile.ZipFile(SOURCE_ZIP, 'r') as source, zipfile.ZipFile(CANDIDATE_ZIP, 'r') as result:
        result_infos = result.infolist()
        result_names = [info.filename for info in result_infos]
        if len(result_names) != len(set(result_names)):
            raise ValueError('release ZIP has duplicate member names')
        crc_error = result.testzip()
        if crc_error:
            raise ValueError(f'release ZIP CRC error: {crc_error}')
        expected_names = set((info.filename for info in source.infolist())) - {OLD_FONT_LICENSE_MEMBER} | set(docs)
        if set(result_names) != expected_names:
            raise ValueError('release ZIP member set differs from the approved delta')
        if {info.filename for info in result_infos if not info.is_dir() and info.filename.startswith('atmosphere/')} != {info.filename for info in source.infolist() if not info.is_dir() and info.filename.startswith('atmosphere/')}:
            raise ValueError('runtime file set changed unexpectedly')
        changed = {FONT_MEMBER, MANIFEST_MEMBER, OLD_FONT_LICENSE_MEMBER, *docs}
        unchanged = sorted(set((info.filename for info in source.infolist())) - changed)
        for member in unchanged:
            if sha256(source.read(member)) != sha256(result.read(member)):
                raise ValueError(f'unmodified member data changed: {member}')
            source_payload = compressed_payload(source, source.getinfo(member))
            result_payload = compressed_payload(result, result.getinfo(member))
            if source_payload != result_payload:
                raise ValueError(f'unmodified compressed member changed: {member}')
        if result.read(FONT_MEMBER) != replacement_data:
            raise ValueError('packaged font does not match the verified bake output')
        if result.read(MANIFEST_MEMBER) != manifest_data:
            raise ValueError('runtime SHA256SUMS does not match release payloads')
        if OLD_FONT_LICENSE_MEMBER in result_names:
            raise ValueError('obsolete font license remains in the release')
        for member, data in docs.items():
            if result.read(member) != data:
                raise ValueError(f'release documentation/source mismatch: {member}')
    CANDIDATE_ZIP.replace(OUTPUT_ZIP)
    report = {'result': 'ok', 'game': '[NS-JP]Le Mirage Mystique', 'platform': 'Nintendo Switch LayeredFS', 'title_id': '0100E81024F40000', 'release': str(OUTPUT_ZIP), 'release_sha256': sha256_file(OUTPUT_ZIP), 'release_size': OUTPUT_ZIP.stat().st_size, 'baseline': str(SOURCE_ZIP), 'baseline_sha256': sha256_file(SOURCE_ZIP), 'font_member': FONT_MEMBER, 'font_sha256': sha256(DERIVED_FONT.read_bytes()), 'font_source': str(SOURCE_TTF), 'font_source_sha256': source_font_sha256, 'font_preview': str(PREVIEW), 'font_bake_report': str(READBACK_REPORT), 'changed_runtime_members': [FONT_MEMBER], 'changed_manifest': MANIFEST_MEMBER, 'removed_obsolete_font_license': OLD_FONT_LICENSE_MEMBER, 'added_documents': sorted(docs), 'unchanged_members_verified_data_and_compressed_payload': len(unchanged), 'runtime_payloads': len(payload_hashes), 'runtime_tested': False, 'text_and_layout_changed_in_this_font_revision': False}
    report_path = REPORT_DIR / '字体补丁验收_20261204.json'
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
