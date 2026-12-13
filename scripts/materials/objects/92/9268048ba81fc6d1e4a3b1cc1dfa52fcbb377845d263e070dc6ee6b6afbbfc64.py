"""Build the startup and name-entry fixes without replacing historical builds."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import defaultdict
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import build_static as resource
from build_eboot_patch import encode_target
from name_entry_patch_20261202 import NAME_ENTRY_TEXTS, patch_keyboard
ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'build_release_fixed_20261202'
BODY_SPACING_METRIC_FILE_OFFSET = 678540

def digest(data):
    return hashlib.sha256(data).hexdigest()

def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def main():
    global OUT
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=OUT)
    parser.add_argument('--prepared', type=Path, default=ROOT / 'translations_prepared.json', help='prepared translation rows to build; accepts a separately audited reflow file')
    args = parser.parse_args()
    OUT = args.output.resolve()
    prepared_path = args.prepared.resolve()
    if OUT.exists():
        raise FileExistsError(f'Refusing to replace an existing build: {OUT}')
    OUT.mkdir()
    original_elf = (ROOT / 'EBOOT.ELF').read_bytes()
    eboot_rows = json.loads((ROOT / 'eboot_translations.json').read_text(encoding='utf-8'))
    for offset, source, target in ((679712, 'ルシア', '露西亚'), (679728, 'ルーシー', '露西'), (679744, 'ほりックマ', '霍利奇熊')):
        expected = source.encode('cp932')
        assert original_elf[offset:offset + 16] == expected + bytes(16 - len(expected))
        eboot_rows.append({'offset': offset, 'file_offset_hex': hex(offset), 'source': source, 'size': len(expected), 'target': target, 'kind': 'default_name_settings_initializer', 'provenance': 'existing_project_default_names; initializer consumer 0x20B38..0x20B94', 'slot_capacity_bytes': 15})
    translations_path = OUT / 'eboot_translations.json'
    write_json(translations_path, eboot_rows)
    write_json(OUT / 'name_entry_texts.json', NAME_ENTRY_TEXTS)
    prepared_bytes = prepared_path.read_bytes()
    prepared = json.loads(prepared_bytes.decode('utf-8'))
    by_file = defaultdict(dict)
    for row in prepared:
        if row['opcode'] >= 77 and row['target'] is not None:
            by_file[row['file']][row['offset']] = row['target']
    source_texts = [row['source'] for row in json.loads((ROOT / 'eboot_text_inventory.json').read_text(encoding='utf-8'))]
    source_texts += [row['source'] for row in eboot_rows]
    source_texts += [row['target'] for row in eboot_rows if row.get('target') is not None]
    source_texts += NAME_ENTRY_TEXTS
    cmap, reserved, fresh = resource.collect_mapping(by_file, source_texts)
    cmap_full = {char: [*pair, resource.glyph_index_pair(*pair)] for char, pair in cmap.items()}
    map_path = OUT / 'glyph_map.json'
    write_json(map_path, cmap_full)
    print(f'Building {len(cmap)} character mappings; all {len(cmap)} glyphs use Light', flush=True)
    mes, scripts = resource.build_mes_archive(by_file, cmap)
    font = resource.build_font(cmap)
    res = resource.build_res_archive(dict(scripts), font, mes)
    for name, payload in (('MES.DAT', mes), ('RES.DAT', res), ('FONT0.IMG', font)):
        (OUT / name).write_bytes(payload)
    text_elf = OUT / 'EBOOT.text.ELF'
    text_audit = OUT / 'eboot_text_audit.json'
    subprocess.run([sys.executable, '-B', '-X', 'utf8', str(ROOT / 'build_eboot_patch.py'), '--translations', str(translations_path), '--glyph-map', str(map_path), '--output', str(text_elf), '--audit', str(text_audit)], check=True)
    patched, keyboard_audit = patch_keyboard(text_elf.read_bytes(), cmap_full)
    assert len(patched) == len(original_elf)
    expected_metric = b'\x01\x00\x00\x00'
    if original_elf[BODY_SPACING_METRIC_FILE_OFFSET:BODY_SPACING_METRIC_FILE_OFFSET + 4] != expected_metric:
        raise AssertionError('EBOOT spacing metric differs from the traced 1px-overlap source')
    if patched[BODY_SPACING_METRIC_FILE_OFFSET:BODY_SPACING_METRIC_FILE_OFFSET + 4] != expected_metric:
        raise AssertionError('Text/name patches unexpectedly modified the spacing metric')
    patched = bytearray(patched)
    patched[BODY_SPACING_METRIC_FILE_OFFSET:BODY_SPACING_METRIC_FILE_OFFSET + 4] = b'\x00\x00\x00\x00'
    patched = bytes(patched)
    spacing_metric_audit = {'elf_virtual_address': '0xA598C', 'file_offset': BODY_SPACING_METRIC_FILE_OFFSET, 'from': 1, 'to': 0, 'glyph_advance_pixels_before': 18, 'glyph_advance_pixels_after': 19, 'glyph_draw_width_pixels': 19, 'effect': 'Removes the 1px overlap between adjacent glyphs; this shared metric also affects other text using the same layout routine.'}
    for row in eboot_rows:
        if row.get('target') is None:
            continue
        start = row['offset']
        encoded = encode_target(row['target'], cmap_full)
        assert patched[start:start + len(encoded) + 1] == encoded + b'\x00'
    final_elf = OUT / 'EBOOT.ELF'
    final_elf.write_bytes(patched)
    write_json(OUT / 'name_entry_audit.json', keyboard_audit)
    combined = json.loads(text_audit.read_text(encoding='utf-8'))
    combined['patched_elf'] = final_elf.name
    combined['patched_elf_sha256'] = digest(patched)
    combined['changed_byte_count'] = sum((a != b for a, b in zip(original_elf, patched)))
    combined['name_entry_audit'] = 'name_entry_audit.json'
    combined['shared_spacing_metric_patch'] = spacing_metric_audit
    write_json(OUT / 'eboot_patch_audit.json', combined)
    subprocess.run([str(ROOT / 'tools_sign_np/sign_elf.exe'), str(final_elf), str(OUT / 'EBOOT.BIN')], check=True)
    subprocess.run([str(ROOT.parent / 'tools/pspdecrypt/pspdecrypt.exe'), f"--outfile={OUT / 'EBOOT.roundtrip.ELF'}", str(OUT / 'EBOOT.BIN')], check=True)
    assert (OUT / 'EBOOT.roundtrip.ELF').read_bytes() == patched
    report = {'title_id': 'ULJM06359', 'game_version': '1.01', 'build_date': '2026-12-02', 'prepared_translations': str(prepared_path), 'prepared_translations_sha256': digest(prepared_bytes), 'mapped_chars': len(cmap), 'new_light_glyphs': len(fresh), 'all_mapped_glyphs_baked_light': len(cmap), 'font_family': '霞鹜文楷 Light', 'font_source_sha256': digest(resource.FONT_PATH.read_bytes()), 'reserved_source_byte_pairs': len(reserved), 'default_name_initializers_added': 3, 'shared_spacing_metric_patch': spacing_metric_audit, 'eboot_translated_rows': combined['translation_rows'], 'encrypted_eboot_roundtrip_exact': True, 'resources': {name: {'size': (OUT / name).stat().st_size, 'sha256': digest((OUT / name).read_bytes())} for name in ('EBOOT.BIN', 'MES.DAT', 'RES.DAT', 'FONT0.IMG')}, 'runtime_tested': False}
    write_json(OUT / 'build_report.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
