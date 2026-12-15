"""Read-only source preparation for the user's MIYAKO PSP localization."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
from pathlib import Path
import hashlib
import importlib.util
import json
import struct
import subprocess
import sys
from datetime import datetime
WORK = Path(__file__).resolve().parent
ISO = Path(_ptp_config.value('input_dc4138aad7'))
DBZIP = Path(_ptp_config.value('input_df87fc64e9'))
SCRIPTS = Path(_ptp_config.value('input_e59644420c'))
sys.path.insert(0, str(SCRIPTS))
import miyako_aw_psp_extract as original

def log(message):
    line = f"{datetime.now().astimezone().isoformat(timespec='seconds')} {message}"
    print(line, flush=True)
    with (WORK / 'audit' / 'prepare_source.log').open('a', encoding='utf-8') as f:
        f.write(line + '\n')

def sha_file(path):
    result = hashlib.sha256()
    with path.open('rb') as f:
        while (block := f.read(4 * 1024 * 1024)):
            result.update(block)
    return result.hexdigest()

def sfo_fields(path):
    data = path.read_bytes()
    magic, version, key_offset, data_offset, count = struct.unpack_from('<4s4I', data)
    if magic != b'\x00PSF':
        raise ValueError('PARAM.SFO magic mismatch')
    fields = {}
    for i in range(count):
        key, fmt, size, maximum, value = struct.unpack_from('<HHIII', data, 20 + i * 16)
        end = data.index(0, key_offset + key)
        name = data[key_offset + key:end].decode('ascii')
        payload = data[data_offset + value:data_offset + value + size]
        fields[name] = int.from_bytes(payload, 'little') if fmt == 1028 else payload.rstrip(b'\x00').decode('utf-8')
    return fields

def main():
    iso_dir = WORK / 'source'
    plain_dir = WORK / 'plain'
    iso_dir.mkdir(exist_ok=True)
    plain_dir.mkdir(exist_ok=True)
    identity_path = WORK / 'audit' / 'source_identity.json'
    if not identity_path.exists():
        log('Hashing original ISO and translation archive')
        identity = {'iso': str(ISO), 'iso_size': ISO.stat().st_size, 'iso_sha256': sha_file(ISO), 'translation_archive': str(DBZIP), 'translation_size': DBZIP.stat().st_size, 'translation_sha256': sha_file(DBZIP), 'original_source_modified': False}
        identity_path.write_text(json.dumps(identity, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    wanted = [*original.ISO_MEMBERS, 'PSP_GAME/PARAM.SFO', 'PSP_GAME/SYSDIR/BOOT.BIN', 'UMD_DATA.BIN']
    if not all(((iso_dir / member).is_file() for member in wanted)):
        log('Extracting only install container, executable, file index and identity metadata')
        original.run_process((original.SEVEN_ZIP, 'x', '-y', '-aoa', '-sccUTF-8', f'-o{iso_dir}', ISO, *wanted))
    fields = sfo_fields(iso_dir / 'PSP_GAME/PARAM.SFO')
    if fields.get('DISC_ID') != 'ULJM06070':
        raise ValueError(f"Unexpected disc: {fields.get('DISC_ID')}")
    (WORK / 'audit' / 'param_sfo.json').write_text(json.dumps(fields, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    elf = iso_dir / 'PSP_GAME/SYSDIR/EBOOT.BIN.dec'
    if not elf.exists():
        log('Preparing MIPS executable for static analysis')
        elf = original.decrypt_executable(iso_dir)
    key = original.read_psb_key(elf)
    index_json = plain_dir / 'fileinfo.json'
    if not index_json.exists():
        log('Reading the effective archive resource index')
        root = original.extract_index(iso_dir, plain_dir, key)
    else:
        root = json.loads(index_json.read_text(encoding='utf-8'))['umd_root']
    inventory = {name: record for name, record in root.items()}
    (WORK / 'audit' / 'root_inventory.json').write_text(json.dumps(inventory, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    log(f'Root index contains {len(root)} entries')
    if not all(((plain_dir / name).exists() for name in original.ROOT_MEMBERS)):
        log('Decrypting the scenario/config/script ranges only')
        description = original.extract_pgd_members(iso_dir, plain_dir, root)
        safe = {k: description[k] for k in ('key_index', 'drm_type', 'file_size', 'mac80')}
        (WORK / 'audit' / 'pgd_structure.json').write_text(json.dumps(safe, indent=2) + '\n', encoding='utf-8')
    if not (plain_dir / 'script_psb' / 'override.psb').exists():
        log('Decoding MDF resource members')
        original.decrypt_info_psbs(plain_dir, key)
    if not (plain_dir / 'font_info.json').exists():
        import mmap
        import btf_pgd
        import btf_unpack
        log('Reading original font category without image/voice payloads')
        with (iso_dir / 'PSP_GAME/INSDIR/INSTALL.BIN').open('rb') as source:
            with mmap.mmap(source.fileno(), 0, access=mmap.ACCESS_READ) as pgd:
                desc = btf_pgd.header_desc(pgd)
                for name in ('font_body.bin', 'font_info.psb.m'):
                    _, size, offset = root[name]
                    payload, _ = btf_pgd.decrypt_range(pgd, offset, size, desc)
                    (plain_dir / name).write_bytes(payload)
        font_index = plain_dir / 'font_info.psb'
        font_index.write_bytes(original.read_mdf_string((plain_dir / 'font_info.psb.m').read_bytes(), key, 'font_info.psb.m'))
        original.run_process((original.PSB_DECOMPILE, font_index))
        btf_unpack.members(str(plain_dir), key, 'font')
    count = 0
    issues = []
    for category in ('scenario', 'config', 'font'):
        folder = plain_dir / f'{category}_psb'
        pending = [p for p in sorted(folder.glob('*.psb')) if not p.with_suffix('.json').exists()]
        if not pending:
            continue
        log(f'Decompiling {len(pending)} {category} PSBs')
        for start in range(0, len(pending), 24):
            batch = pending[start:start + 24]
            output = original.run_process((original.PSB_DECOMPILE, *batch))
            with (WORK / 'audit' / 'psb_decompile.log').open('a', encoding='utf-8') as f:
                f.write(output + '\n')
            for path in batch:
                if not path.with_suffix('.json').exists():
                    if category == 'scenario':
                        raise RuntimeError(f'Decompilation missing: {path.name}')
                    issues.append({'category': category, 'name': path.name, 'status': 'requires_custom_reader'})
            count += len(batch)
            log(f'{category}: {min(start + len(batch), len(pending))}/{len(pending)} members ready')
    default, marked = original.get_default_name(plain_dir)
    output_path = WORK / 'audit' / 'baseline_extracted.txt'
    stats = original.extract_rows(plain_dir, output_path, default, marked)
    result = {'disc_id': fields['DISC_ID'], 'default_name': default, 'default_script_name': marked, 'generic_decompiler_issues': issues, 'extracted_text': str(output_path), **stats}
    (WORK / 'audit' / 'baseline_summary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    db_out = WORK / 'translations'
    db_out.mkdir(exist_ok=True)
    if not any(db_out.iterdir()):
        original.run_process((original.SEVEN_ZIP, 'x', '-y', '-sccUTF-8', *(['-p' + __import__('os').environ['PRETRANS_ARCHIVE_PASSWORD']] if __import__('os').environ.get('PRETRANS_ARCHIVE_PASSWORD') else []), f'-o{db_out}', DBZIP))
    log('Source preparation complete: ' + json.dumps(result, ensure_ascii=False))
if __name__ == '__main__':
    main()
