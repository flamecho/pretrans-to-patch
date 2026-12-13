# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract story text from 雅恋～MIYAKO～ あわゆきのうたげ (PSP-JP)."""
import argparse
import json
import mmap
import os
import re
import struct
import subprocess
import sys
from collections import Counter
from pathlib import Path
SCRIPTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS_DIR))
import btf_mdf
import btf_pgd
import btf_unpack
DEFAULT_ISO = Path(__import__('os').environ.get('PRETRANS_PATH_592CA3690A3B', 'input/[PSP-JP]雅恋～MIYAKO～ あわゆきのうたげ.iso'))
DEFAULT_OUTPUT = Path(__import__('os').environ.get('PRETRANS_PATH_6C57F5BCFE84', 'input/[PSP-JP]雅恋～MIYAKO～ あわゆきのうたげ.txt'))
DEFAULT_WORK = Path(__import__('os').environ.get('PRETRANS_PATH_BC3FE199ABC7', 'work'))
SEVEN_ZIP = Path(__import__('os').environ.get('PRETRANS_PATH_0282BA9E3AC3', '7z'))
PSP_DECRYPT = Path(__import__('os').environ.get('PRETRANS_PATH_647E2F0D0C4D', 'input/pspdecrypt.exe'))
PSB_DECOMPILE = Path(__import__('os').environ.get('PRETRANS_PATH_D14F363C1495', 'input/PsbDecompile.exe'))
PLAYER_MACRO = '$cf.playerName;'
RUBY_TAG = re.compile('\\[[^\\]\\r\\n]*\\]')
UNRESOLVED_MACRO = re.compile('\\$[A-Za-z0-9_.]+;')
ROOT_MEMBERS = ('config_body.bin', 'config_info.psb.m', 'scenario_body.bin', 'scenario_info.psb.m', 'script_body.bin', 'script_info.psb.m')
ISO_MEMBERS = ('PSP_GAME/INSDIR/INSTALL.BIN', 'PSP_GAME/SYSDIR/EBOOT.BIN', 'PSP_GAME/USRDIR/fileinfo.psb.m')

def run_process(command, cwd=None):
    result = subprocess.run([str(item) for item in command], cwd=str(cwd) if cwd else None, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')
    if result.returncode:
        raise RuntimeError(f'Command failed ({result.returncode}): {command[0]}\n{result.stdout[-4000:]}')
    return result.stdout

def decrypt_executable(iso_dir):
    eboot = iso_dir / 'PSP_GAME' / 'SYSDIR' / 'EBOOT.BIN'
    run_process((PSP_DECRYPT, eboot))
    decrypted = eboot.with_name('EBOOT.BIN.dec')
    if not decrypted.is_file() or decrypted.read_bytes()[:4] != b'\x7fELF':
        raise ValueError('EBOOT decryption did not produce a MIPS ELF')
    return decrypted

def read_psb_key(elf_path):
    data = elf_path.read_bytes()
    matches = list(re.finditer(b'ULJM\\d{5}\\x00{1,4}([A-Za-z0-9]{13})\\x00{1,4}', data))
    keys = {match.group(1).decode('ascii') for match in matches}
    if len(keys) != 1:
        raise ValueError(f'Expected one 13-byte PSB key after DISC_ID; found {keys}')
    return keys.pop()

def read_mdf_string(data, key, filename):
    plain = btf_mdf.mdf_decrypt(data, key, filename, 131)
    if plain[:4] != b'PSB\x00':
        raise ValueError(f'{filename}: MDF output is not a PSB')
    return plain

def extract_index(iso_dir, plain_dir, key):
    source = iso_dir / 'PSP_GAME' / 'USRDIR' / 'fileinfo.psb.m'
    target = plain_dir / 'fileinfo.psb'
    target.write_bytes(read_mdf_string(source.read_bytes(), key, source.name))
    run_process((PSB_DECOMPILE, target))
    index_path = plain_dir / 'fileinfo.json'
    if not index_path.is_file():
        raise FileNotFoundError(index_path)
    index = json.loads(index_path.read_text(encoding='utf-8'))
    root = index.get('umd_root')
    if not isinstance(root, dict):
        raise ValueError('fileinfo PSB has no umd_root mapping')
    return root

def extract_pgd_members(iso_dir, plain_dir, root):
    pgd_path = iso_dir / 'PSP_GAME' / 'INSDIR' / 'INSTALL.BIN'
    with pgd_path.open('rb') as stream:
        with mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as pgd:
            desc = btf_pgd.header_desc(pgd)
            if not desc['mac80']:
                raise ValueError('PGD MAC validation failed')
            if desc['key_index'] != 1 or desc['drm_type'] != 1:
                raise ValueError(f'Unexpected PGD header: {desc}')
            for name in ROOT_MEMBERS:
                record = root.get(name)
                if not isinstance(record, list) or len(record) != 3:
                    raise ValueError(f'Unexpected umd_root record for {name}: {record}')
                _, size, offset = record
                size, offset = (int(size), int(offset))
                if offset < 0 or size <= 0 or offset + size > desc['file_size']:
                    raise ValueError(f'Invalid PGD range for {name}: {record}')
                payload, _ = btf_pgd.decrypt_range(pgd, offset, size, desc)
                (plain_dir / name).write_bytes(payload)
    return desc

def decrypt_info_psbs(plain_dir, key):
    for category in ('scenario', 'config', 'script'):
        name = f'{category}_info.psb.m'
        source = plain_dir / name
        target = plain_dir / f'{category}_info.psb'
        target.write_bytes(read_mdf_string(source.read_bytes(), key, name))
        run_process((PSB_DECOMPILE, target))
        json_path = plain_dir / f'{category}_info.json'
        if not json_path.is_file():
            raise FileNotFoundError(json_path)
    for category in ('scenario', 'config', 'script'):
        btf_unpack.members(str(plain_dir), key, category)

def string_field(data, field):
    needle = field.encode('utf-8')
    marker = b'\x10\x00\x00\x08'
    positions = []
    start = 0
    while True:
        position = data.find(needle, start)
        if position < 0:
            break
        value_start = position + len(needle)
        if data[value_start:value_start + len(marker)] == marker:
            length = struct.unpack_from('<I', data, value_start + len(marker))[0]
            begin = value_start + len(marker) + 4
            end = begin + length
            if end <= len(data):
                positions.append(data[begin:end].decode('utf-8'))
        start = position + 1
    if not positions:
        raise ValueError(f'Could not read {field} from override PSB')
    return positions[0]

def get_default_name(plain_dir):
    override = plain_dir / 'script_psb' / 'override.psb'
    data = override.read_bytes()
    default_name = string_field(data, 'DEFAULT_NAME')
    script_name = string_field(data, 'DEFAULT_NAME_SCRIPT')
    if not default_name or script_name != default_name + '○':
        raise ValueError(f'Unexpected protagonist-name constants: {default_name!r}, {script_name!r}')
    return (default_name, script_name)

def normalize_text(value, default_name, stats):
    if not isinstance(value, str):
        raise TypeError(f'Expected text string, got {type(value).__name__}')
    stats['ruby_tags'] += len(RUBY_TAG.findall(value))
    text = RUBY_TAG.sub('', value)
    text = text.replace('\r', '').replace('\n', '').replace('\t', '')
    source_control = '指し示されたのは\x14 \x14 予想より厚い本だった。'
    if '\x14' in text:
        if text != source_control:
            raise ValueError(f'Unexpected source control character: {text!r}')
        text = text.replace('\x14 \x14 ', '')
        stats['source_control_pairs_removed'] += 1
    stats['name_expansions'] += text.count(PLAYER_MACRO)
    text = text.replace(PLAYER_MACRO, default_name)
    if '[' in text or ']' in text:
        raise ValueError(f'Unresolved bracket markup: {text[:160]!r}')
    unresolved = UNRESOLVED_MACRO.findall(text)
    if unresolved:
        raise ValueError(f'Unresolved macro(s) {unresolved}: {text[:160]!r}')
    return text

def load_psb_json(path):
    return json.loads(path.read_text(encoding='utf-8'))

def extract_rows(plain_dir, output_path, default_name, script_name):
    scenario_dir = plain_dir / 'scenario_psb'
    scenario_info = load_psb_json(plain_dir / 'scenario_info.json')
    scenelist = load_psb_json(scenario_dir / 'scenelist.json').get('list')
    if not isinstance(scenelist, list):
        raise ValueError('scenelist PSB has no list')
    scenario_files = {}
    for path in scenario_dir.glob('*.json'):
        if path.name.endswith('.resx.json') or path.stem in {'scenelist', 'charvoice', 'classlist'}:
            continue
        document = load_psb_json(path)
        if 'scenes' in document:
            scenario_files[path.stem] = document
    source_scenes = {(storage, scene.get('label')): scene for storage, document in scenario_files.items() for scene in document.get('scenes', [])}
    indexed_storages = set(scenario_info.get('file_info', {}))
    if indexed_storages != set(scenario_files) | {'charvoice', 'classlist', 'scenelist'}:
        raise ValueError('scenario_info file set does not match decoded scenario members')
    scene_keys = [(entry.get('storage'), entry.get('target')) for entry in scenelist]
    if len(scene_keys) != len(set(scene_keys)):
        raise ValueError('Duplicate storage/target pair in scenelist')
    if set(scene_keys) != set(source_scenes):
        missing = set(scene_keys) - set(source_scenes)
        extra = set(source_scenes) - set(scene_keys)
        raise ValueError(f'Scene coverage mismatch; missing={list(missing)[:8]} extra={list(extra)[:8]}')
    stats = Counter()
    lines = []
    story_storages = set()
    speakers = set()
    for entry in scenelist:
        storage = entry['storage']
        if storage.startswith('test'):
            stats['test_scenes_excluded'] += 1
            continue
        if not storage.startswith('s_'):
            raise ValueError(f'Unclassified scenario storage: {storage}')
        story_storages.add(storage)
        stats['story_scenes'] += 1
        scene = source_scenes[storage, entry['target']]
        texts = scene.get('texts') or []
        selects = scene.get('selects') or []
        expected_count = len(texts) + int(not texts and bool(selects))
        if entry.get('textCount') != expected_count:
            raise ValueError(f"{storage} {entry['target']}: textCount={entry.get('textCount')} but parsed texts/select node imply {expected_count}")
        stats['text_records'] += len(texts)
        if not texts and selects:
            stats['select_only_nodes'] += 1
        for row in texts:
            if not isinstance(row, list) or len(row) < 3:
                raise ValueError(f'Unexpected text record: {row!r}')
            text = normalize_text(row[2], default_name, stats)
            if not text.strip():
                stats['empty_text_records'] += 1
                continue
            speaker = row[0] if isinstance(row[0], str) else ''
            if speaker == script_name:
                speaker = default_name
                stats['heroine_nameplates'] += 1
            elif speaker:
                stats['named_text_records'] += 1
            else:
                stats['narration_records'] += 1
            if speaker:
                speakers.add(speaker)
            lines.append(f'{speaker}{text}')
        for choice in selects:
            if not isinstance(choice, dict) or not isinstance(choice.get('text'), str):
                raise ValueError(f'Unexpected choice record: {choice!r}')
            text = normalize_text(choice['text'], default_name, stats)
            if text.strip():
                lines.append(text)
                stats['choices'] += 1
    dictionary_path = plain_dir / 'config_psb' / 'specialdictionary.json'
    dictionary = load_psb_json(dictionary_path).get('dic', {}).get('data')
    if not isinstance(dictionary, list):
        raise ValueError('specialdictionary has no dic.data list')
    for entry in dictionary:
        if not isinstance(entry, dict) or not isinstance(entry.get('key'), str):
            raise ValueError(f'Unexpected dictionary record: {entry!r}')
        definition = entry.get('data')
        if not isinstance(definition, str) or not definition.strip():
            stats['dictionary_headers'] += 1
            continue
        definition = normalize_text(definition, default_name, stats).strip()
        lines.append(f"【{entry['key']}】{definition}")
        stats['dictionary_entries'] += 1
    if stats['name_expansions'] != 212:
        raise ValueError(f"Unexpected default-name macro count: {stats['name_expansions']}")
    if stats['choices'] == 0 or stats['dictionary_entries'] == 0:
        raise ValueError('Expected story choices and glossary entries were not found')
    if any((not line for line in lines)):
        raise ValueError('Output contains an empty line')
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open('w', encoding='utf-8-sig', newline='\n') as output:
        output.write('\n'.join(lines) + '\n')
    stats['story_storages'] = len(story_storages)
    stats['output_rows'] = len(lines)
    stats['unique_speakers'] = len(speakers)
    return stats

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iso', type=Path, default=DEFAULT_ISO)
    parser.add_argument('--out', type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument('--work', type=Path, default=DEFAULT_WORK)
    parser.add_argument('--reuse-work', action='store_true')
    parser.add_argument('--force', action='store_true')
    args = parser.parse_args()
    for required in (args.iso, SEVEN_ZIP, PSP_DECRYPT, PSB_DECOMPILE):
        if not required.is_file():
            raise FileNotFoundError(required)
    if args.out.exists() and (not args.force):
        raise FileExistsError(f'Output already exists: {args.out}')
    if args.work.exists() and (not args.reuse_work) and any(args.work.iterdir()):
        raise FileExistsError(f'Work directory is not empty: {args.work}')
    iso_dir = args.work / 'iso'
    plain_dir = args.work / 'plain'
    iso_dir.mkdir(parents=True, exist_ok=True)
    plain_dir.mkdir(parents=True, exist_ok=True)
    run_process((SEVEN_ZIP, 'x', '-y', '-aoa', f'-o{iso_dir}', args.iso, *ISO_MEMBERS))
    for member in ISO_MEMBERS:
        target = iso_dir / Path(member.replace('/', os.sep))
        if not target.is_file():
            raise FileNotFoundError(target)
    elf_path = decrypt_executable(iso_dir)
    key = read_psb_key(elf_path)
    root = extract_index(iso_dir, plain_dir, key)
    pgd_info = extract_pgd_members(iso_dir, plain_dir, root)
    decrypt_info_psbs(plain_dir, key)
    default_name, script_name = get_default_name(plain_dir)
    stats = extract_rows(plain_dir, args.out, default_name, script_name)
    print(json.dumps({'output': str(args.out), 'psb_key_source': 'EBOOT.BIN.dec, DISC_ID-adjacent 13-byte key', 'default_name': default_name, 'pgd_file_size': pgd_info['file_size'], **stats}, ensure_ascii=False))
if __name__ == '__main__':
    main()
