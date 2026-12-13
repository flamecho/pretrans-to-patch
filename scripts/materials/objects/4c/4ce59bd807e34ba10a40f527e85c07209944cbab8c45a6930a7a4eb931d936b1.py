from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_50b437fb59 as _ptp_config
import hashlib
import json
from pathlib import Path
import re
import sys
import UnityPy
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(Path(_ptp_config.value('input_a4c3111413'))))
import build_font_replacements as font_builder
import redirect_static_native_literals as native
SOURCE_METADATA = ROOT / 'stage_complete_eden_2026-12-03_v0.3.4_from_v0.3.0' / 'payload' / 'romfs' / 'Data' / 'Managed' / 'Metadata' / 'global-metadata.dat'
SOURCE_MAIN = ROOT / 'reports' / 'extraction_reaudit' / 'main'
SELECTOR_REPORT = ROOT / 'stage_static_native_context_2026-12-02_v5_nameplates' / 'redirect_report.json'
RELEASE_REPORT = ROOT / 'reports' / 'complete_release_2026-12-03_v0.3.4.json'
OUTPUT_ROOT = ROOT / 'stage_nameplate_romfs_only_2026-12-03_v1'
OUTPUT_METADATA = OUTPUT_ROOT / 'romfs' / 'Data' / 'Managed' / 'Metadata' / 'global-metadata.dat'
OUTPUT_REPORT = ROOT / 'reports' / 'nameplate_romfs_only_2026-12-03_v1.json'
NAMEPLATE_KINDS = {'dialogue_nameplate', 'dialogue_nameplate_supplement'}
TRANSLATED_KINDS = NAMEPLATE_KINDS | {'default_name_initialization'}
MARKUP_RE = re.compile('<[^>]*>|\\{[^{}]*\\}')
FONT_BUNDLES = ('0a7e4768858a7d93dfd4571e0c3ddff3.bundle', 'd468f7d442dc18da0e6b5a7719f4a4da.bundle')

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def main() -> None:
    audit = json.loads(OUTPUT_REPORT.read_text(encoding='utf-8'))
    selector_report = json.loads(SELECTOR_REPORT.read_text(encoding='utf-8'))
    selectors = [row for row in selector_report['target_selectors'] if row['kind'] in TRANSLATED_KINDS]
    nameplates = [row for row in selectors if row['kind'] in NAMEPLATE_KINDS]
    if len(nameplates) != 264 or sum((row['kind'] == 'default_name_initialization' for row in selectors)) != 1:
        raise ValueError('Audited nameplate/default-name selector counts changed.')
    source_bytes = SOURCE_METADATA.read_bytes()
    candidate_bytes = OUTPUT_METADATA.read_bytes()
    source_literals = native.literals(source_bytes)
    candidate_literals = native.literals(candidate_bytes)
    if len(candidate_literals) != len(source_literals):
        raise ValueError('Candidate metadata literal count changed.')
    expected_by_id: dict[int, str] = {}
    for row in selectors:
        literal_id = int(row['source_id'])
        target = row['target']
        previous = expected_by_id.setdefault(literal_id, target)
        if previous != target:
            raise ValueError(f'Conflicting target strings for literal {literal_id}.')
        if candidate_literals[literal_id] != target:
            raise ValueError(f'Literal {literal_id} did not read back as translated.')
        if source_literals[literal_id] not in {row['source'], target}:
            raise ValueError(f'Unexpected baseline value at literal {literal_id}.')
    changed_ids = {index for index, (before, after) in enumerate(zip(source_literals, candidate_literals)) if before != after}
    expected_changed_ids = {literal_id for literal_id, target in expected_by_id.items() if source_literals[literal_id] != target}
    if changed_ids != expected_changed_ids:
        raise ValueError('Candidate changed a different set of literal IDs.')
    main_bytes = SOURCE_MAIN.read_bytes()
    _, arrays, *_ = native.trace_stores(main_bytes, len(source_literals))
    for row in selectors:
        traces = arrays.get(int(row['array_pc']), {}).get('stores', {}).get(int(row['slot']), [])
        ids = {int(trace['literal_id']) for trace in traces}
        if ids != {int(row['source_id'])}:
            raise ValueError(f"Source main selector {row['array_pc']:#x}/{row['slot']} does not resolve to the audited literal ID.")
    runtime_files = [path for path in OUTPUT_ROOT.rglob('*') if path.is_file()]
    if runtime_files != [OUTPUT_METADATA]:
        raise ValueError('Candidate is not a single-file RomFS-only overlay.')
    if OUTPUT_METADATA.relative_to(OUTPUT_ROOT / 'romfs').as_posix() != 'Data/Managed/Metadata/global-metadata.dat':
        raise ValueError('Candidate metadata has the wrong RomFS-relative path.')
    release = json.loads(RELEASE_REPORT.read_text(encoding='utf-8'))
    font_stage = Path(release['font_audit']['font_stage'])
    font_root = font_stage / 'romfs' / 'Data' / 'StreamingAssets' / 'aa' / 'Switch'
    required_codepoints = {ord(char) for row in selectors for char in MARKUP_RE.sub('', row['target']) if char not in '\r\n\t'}
    font_results = []
    for bundle_name in FONT_BUNDLES:
        bundle_path = font_root / bundle_name
        if not bundle_path.is_file():
            raise FileNotFoundError(bundle_path)
        environment = UnityPy.load(bundle_path.read_bytes())
        faces = []
        for obj in environment.objects:
            if obj.type.name != 'MonoBehaviour' or getattr(obj.serialized_type, 'script_id', None) != font_builder.SDF_TYPE_GUID:
                continue
            tree = obj.read_typetree()
            if 'm_CharacterTable' not in tree or 'm_GlyphTable' not in tree:
                continue
            codepoints = {int(item['m_Unicode']) for item in tree['m_CharacterTable']}
            if codepoints and 'Nameplate' in str(tree.get('m_Name', '')):
                faces.append((str(tree['m_Name']), codepoints))
        if len(faces) != 1:
            raise ValueError(f'Expected one populated nameplate TMP face in {bundle_name}; found {len(faces)}.')
        face_name, codepoints = faces[0]
        missing = sorted(required_codepoints - codepoints)
        if missing:
            raise ValueError(f'{bundle_name} misses nameplate codepoints: ' + ', '.join((f'U+{value:04X}' for value in missing[:32])))
        font_results.append({'bundle': bundle_name, 'face': face_name, 'face_codepoints': len(codepoints), 'required_codepoints': len(required_codepoints), 'missing_codepoints': 0})
    audit['checks'].update({'all_nameplate_and_default_literals_read_back': True, 'only_expected_literal_ids_changed': True, 'source_main_selector_ids_preserved': True, 'single_romfs_file_only': True, 'ips_included': False, 'runtime_tested': False})
    audit['font_coverage'] = {'family': release['font_audit']['font_families']['dialogue_and_nameplates'], 'nameplate_selectors_checked': len(nameplates), 'default_name_initializers_checked': 1, 'required_renderable_codepoints': len(required_codepoints), 'missing_codepoints': 0, 'faces': font_results, 'static_asset_readback_only': True}
    audit['candidate_readback'] = {'source_metadata_sha256': sha256(source_bytes), 'candidate_metadata_sha256': sha256(candidate_bytes), 'source_literal_count': len(source_literals), 'candidate_literal_count': len(candidate_literals), 'rewritten_literal_ids': len(changed_ids), 'romfs_file_count': len(runtime_files)}
    OUTPUT_REPORT.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'status': 'PASS', 'candidate_sha256': sha256(candidate_bytes), 'nameplate_selectors': len(nameplates), 'default_name_initializers': 1, 'rewritten_literal_ids': len(changed_ids), 'required_font_codepoints': len(required_codepoints), 'missing_font_codepoints': 0, 'font_faces': font_results, 'romfs_file_count': len(runtime_files), 'ips_included': False, 'runtime_tested': False}, ensure_ascii=True))
if __name__ == '__main__':
    main()
