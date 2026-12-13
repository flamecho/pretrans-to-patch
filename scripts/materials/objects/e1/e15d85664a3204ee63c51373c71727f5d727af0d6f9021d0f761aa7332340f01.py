from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import zipfile
import UnityPy
ROOT = Path(__file__).resolve().parents[1]
TITLE_ID = '01006530151F0000'
DATA_MEMBER = f'atmosphere/contents/{TITLE_ID}/romfs/Data/data.unity3d'
SCENE_MEMBER = f'atmosphere/contents/{TITLE_ID}/romfs/Data/StreamingAssets/scene/scene'
DEFAULT_PACKAGE = Path(_ptp_config.value('input_a242225db3'))
DEFAULT_LEDGER = ROOT / _ptp_config.value('input_28596bdbe0') / 'translation_ledger.jsonl'
DEFAULT_FONT = ROOT / '_shared' / 'fonts' / 'LXGWWenKai-Regular.ttf'
DEFAULT_OUTPUT = Path(_ptp_config.value('input_6a1145806d'))
DEFAULT_WORK = ROOT / _ptp_config.value('input_89246108ca')
HAN_RANGES = ((13312, 40959), (63744, 64255))

def is_han(character: str) -> bool:
    codepoint = ord(character)
    return any((start <= codepoint <= end for start, end in HAN_RANGES))

def read_target_han(ledger_path: Path) -> set[str]:
    target_characters = set()
    with ledger_path.open(encoding='utf-8') as ledger_file:
        for line in ledger_file:
            record = json.loads(line)
            target_characters.update((character for character in record['target'] if is_han(character)))
    if not target_characters:
        raise ValueError('translation ledger contains no Han target characters')
    return target_characters

def find_tmp_schema(bundle: bytes):
    environment = UnityPy.load(bundle)
    for obj in environment.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        try:
            tree = obj.read_typetree()
        except Exception:
            continue
        if 'm_CharacterTable' in tree and tree.get('m_Name', '').endswith(' SDF'):
            return obj.serialized_type.nodes
    raise ValueError('base patch scene bundle has no TMP SDF schema')

def find_tmp_font(bundle: bytes, template_nodes):
    environment = UnityPy.load(bundle)
    mono_behaviours = [obj for obj in environment.objects if obj.type.name == 'MonoBehaviour']
    preferred = [obj for obj in mono_behaviours if obj.assets_file.name == 'resources.assets']
    candidates = preferred + [obj for obj in mono_behaviours if obj.assets_file.name != 'resources.assets']
    for obj in candidates:
        try:
            tree = obj.read_typetree(nodes=template_nodes, check_read=False)
        except Exception:
            continue
        if 'm_CharacterTable' in tree and tree.get('m_Name', '').endswith(' SDF'):
            return (obj, tree)
    raise ValueError('base package data.unity3d has no TMP SDF font asset')

def member_ending(names: list[str], suffix: str) -> str:
    matches = [name for name in names if name.endswith(suffix)]
    if len(matches) != 1:
        raise ValueError(f'expected one ZIP member ending in {suffix!r}, found {len(matches)}')
    return matches[0]

def main() -> None:
    parser = argparse.ArgumentParser(description='Patch missing translated Han glyphs into the existing TMP SDF atlas.')
    parser.add_argument('--package', type=Path, default=DEFAULT_PACKAGE)
    parser.add_argument('--ledger', type=Path, default=DEFAULT_LEDGER)
    parser.add_argument('--font', type=Path, default=DEFAULT_FONT)
    parser.add_argument('--output', type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument('--work', type=Path, default=DEFAULT_WORK)
    args = parser.parse_args()
    if not args.package.is_file() or not args.ledger.is_file() or (not args.font.is_file()):
        raise FileNotFoundError('the base patch, translation ledger, and WenKai font are required')
    if args.output.resolve() == args.package.resolve():
        raise ValueError('output must not overwrite the base package')
    sys.path.insert(0, str(ROOT / 'tools'))
    from build_kamigami_patch import PATCH_VERSION, patch_tmp_font_atlas, texture_fingerprints
    with zipfile.ZipFile(args.package) as source_archive:
        if source_archive.testzip():
            raise ValueError('base patch ZIP CRC check failed')
        source_members = source_archive.namelist()
        source_report_member = member_ending(source_members, '校验报告.json')
        source_readme_member = member_ending(source_members, '安装说明.txt')
        source_sums_member = member_ending(source_members, 'SHA256SUMS.txt')
        data_payload = source_archive.read(DATA_MEMBER)
        scene_payload = source_archive.read(SCENE_MEMBER)
        report = json.loads(source_archive.read(source_report_member))
        readme = source_archive.read(source_readme_member).decode('utf-8')
    template_nodes = find_tmp_schema(scene_payload)
    font_obj, font_tree = find_tmp_font(data_payload, template_nodes)
    existing_characters = {row['m_Unicode'] for row in font_tree['m_CharacterTable']}
    target_characters = read_target_han(args.ledger)
    missing_characters = {character for character in target_characters if ord(character) not in existing_characters}
    if not missing_characters:
        raise ValueError('all translated Han characters already exist in the TMP atlas')
    original_textures = texture_fingerprints(data_payload)
    counts = Counter()
    patched_payload, expected = patch_tmp_font_atlas(data_payload, args.font, missing_characters, template_nodes, counts, (font_obj.assets_file.name, font_obj.path_id))
    patched_textures = texture_fingerprints(patched_payload)
    changed_textures = {key for key, fingerprint in original_textures.items() if patched_textures.get(key) != fingerprint}
    expected_texture = (expected['asset_file'], expected['texture_path_id'])
    if changed_textures != {expected_texture}:
        raise AssertionError(f'font-only patch changed unexpected textures: {changed_textures!r}')
    data_hash = hashlib.sha256(patched_payload).hexdigest()
    report['version'] = PATCH_VERSION
    report['scope'] += '; 补齐译文汉字的 TMP SDF 字形图集，保留原有场景文本、布局及非字库纹理'
    report['source']['font_patch_base_package'] = args.package.name
    report['source']['font_patch_base_sha256'] = hashlib.sha256(args.package.read_bytes()).hexdigest()
    report['counts'].update(counts)
    report['font']['dialogue_tmp_font'] = {'font_asset': expected['asset_file'], 'font_path_id': expected['font_path_id'], 'atlas_texture_path_id': expected['texture_path_id'], 'atlas_width': expected['width'], 'atlas_height': expected['height'], 'wenkai_han_glyphs_added': len(expected['characters']), 'existing_han_glyphs_replaced': counts['tmp_font_characters_replaced'], 'missing_han_glyphs': 0}
    report['font']['missing_chars'] = []
    report['image_assets'].update({'texture_objects_changed': 1, 'non_font_texture_objects_changed': 0, 'font_atlas_texture_objects_changed': 1, 'artwork_texture_objects_changed': 0})
    report['payloads']['Data/data.unity3d'] = {'bytes': len(patched_payload), 'sha256': data_hash}
    report['runtime_tested'] = False
    report_bytes = (json.dumps(report, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    readme_lines = readme.splitlines()
    description_index = next((index for index, line in enumerate(readme_lines) if line.startswith('本版使用 ')), None)
    if description_index is None:
        raise ValueError('base package has no patch-scope paragraph in its README')
    readme_lines[description_index] = f"本版基于 v0.2.1 补丁，向对白 TMP SDF 字库新增 {len(expected['characters'])} 个缺失译文汉字字形；剧情译文、姓名宏、原有页面边界和菜单/日志字库设置保持不变。"
    readme = '\n'.join(readme_lines) + '\n'
    readme_bytes = readme.encode('utf-8')
    args.work.mkdir(parents=True, exist_ok=True)
    (args.work / 'patch_report.json').write_bytes(report_bytes)
    sums = ''.join((f"{payload['sha256']}  atmosphere/contents/{TITLE_ID}/romfs/{path}\n" for path, payload in report['payloads'].items())).encode('utf-8')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.package) as source_archive, zipfile.ZipFile(args.output, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as output_archive:
        replacements = {DATA_MEMBER: patched_payload, source_report_member: report_bytes, source_readme_member: readme_bytes, source_sums_member: sums}
        for info in source_archive.infolist():
            payload = replacements.get(info.filename)
            if payload is None:
                payload = source_archive.read(info.filename)
            output_archive.writestr(info, payload, compress_type=info.compress_type, compresslevel=6)
    with zipfile.ZipFile(args.output) as output_archive:
        corrupt = output_archive.testzip()
        if corrupt:
            raise AssertionError(f'repaired package ZIP CRC failure: {corrupt}')
        if hashlib.sha256(output_archive.read(DATA_MEMBER)).hexdigest() != data_hash:
            raise AssertionError('final ZIP TMP bundle does not match its verified hash')
        final_report = json.loads(output_archive.read(source_report_member))
        if final_report['version'] != PATCH_VERSION or final_report['runtime_tested']:
            raise AssertionError('final ZIP report metadata mismatch')
    print(json.dumps({'output': str(args.output), 'bytes': args.output.stat().st_size, 'sha256': hashlib.sha256(args.output.read_bytes()).hexdigest(), 'font_characters_added': counts['tmp_font_glyphs_added'], 'atlas_width': counts['tmp_font_atlas_width'], 'atlas_height': counts['tmp_font_atlas_height'], 'changed_texture_count': len(changed_textures), 'runtime_tested': False}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
