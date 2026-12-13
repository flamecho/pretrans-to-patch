from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import csv
import hashlib
import importlib.util
import io
import json
import sys
import zipfile
from collections import Counter
from pathlib import Path, PurePosixPath
sys.stdout.reconfigure(encoding='utf-8')
ROOT = Path(_ptp_config.value('input_0c07f73139'))
WORK = ROOT / _ptp_config.value('input_83614ac162')
PACKAGE_IN = Path(_ptp_config.value('input_1f54aea4cf'))
RELEASE_DIR = Path(_ptp_config.value('input_3676cfd8e6'))
STEM = '[PSV-JP]Goes！_v1.02_简体中文补丁_霞鹜文楷_20261202_r4'
MAX_LINE = 31

def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f'cannot load {path}')
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module
B = load_module('build_fix_verify', WORK / 'build_fix.py')
G = B.G

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def verify_archive_package(path: Path, kind: str):
    with zipfile.ZipFile(path) as archive:
        bad = archive.testzip()
        if bad:
            raise ValueError(f'CRC error in {path}: {bad}')
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError(f'duplicate ZIP member in {path}')
        for name in names:
            member = PurePosixPath(name)
            if member.is_absolute() or '..' in member.parts:
                raise ValueError(f'unsafe ZIP path in {path}: {name}')
        manifest = json.loads(archive.read('manifest.json').decode('utf-8'))
        declared = {entry['path']: entry for entry in manifest['files']}
        if set(declared) != set(names) - {'manifest.json'}:
            raise ValueError(f'manifest does not cover all payloads in {path}')
        for name, entry in declared.items():
            data = archive.read(name)
            if len(data) != entry['bytes'] or sha256(data) != entry['sha256']:
                raise ValueError(f'payload hash mismatch in {path}: {name}')
        if kind == 'repatch':
            expected_paths = {'rePatch/PCSG00367/cmp.psarc', 'rePatch/PCSG00367/patch01.psarc', 'rePatch/PCSG00367/system/ctitle.csv', 'rePatch/PCSG00367/font/FOT-AnitoStd-M.otf', 'README_安装说明.txt', 'LICENSE_LXGW_WenKai_OFL.txt', 'static-verification.json', 'manifest.json'}
            if set(names) != expected_paths:
                raise ValueError(f'unexpected rePatch package paths: {names}')
            cmp_raw = archive.read('rePatch/PCSG00367/cmp.psarc')
            update_raw = archive.read('rePatch/PCSG00367/patch01.psarc')
            ctitle = archive.read('rePatch/PCSG00367/system/ctitle.csv')
            font = archive.read('rePatch/PCSG00367/font/FOT-AnitoStd-M.otf')
        else:
            expected_paths = {'app/PCSG00367/cmp.psarc', 'app/PCSG00367/eboot.bin', 'app/PCSG00367/font/FOT-AnitoStd-M.otf', 'app/PCSG00367/system/ctitle.csv', 'patch/PCSG00367/patch01.psarc', 'README_安装说明.txt', 'LICENSE_LXGW_WenKai_OFL.txt', 'static-verification.json', 'manifest.json'}
            if set(names) != expected_paths:
                raise ValueError(f'unexpected Vita3K overlay paths: {names}')
            cmp_raw = archive.read('app/PCSG00367/cmp.psarc')
            update_raw = archive.read('patch/PCSG00367/patch01.psarc')
            ctitle = archive.read('app/PCSG00367/system/ctitle.csv')
            font = archive.read('app/PCSG00367/font/FOT-AnitoStd-M.otf')
            eboot = archive.read('app/PCSG00367/eboot.bin')
    data = json.loads(zipfile.ZipFile(path).read('static-verification.json').decode('utf-8'))
    return {'path': str(path), 'bytes': path.stat().st_size, 'sha256': sha256(path.read_bytes()), 'member_count': len(names), 'cmp_raw': cmp_raw, 'update_raw': update_raw, 'ctitle': ctitle, 'font': font, 'eboot': eboot if kind == 'vita3k' else None, 'static': data}

def verify_soft_lines(source: str, old_target: str, new_target: str, context: str):
    source_groups, _ = B.parse_marked(source)
    old_flat = old_target.replace('\\', '')
    new_flat = new_target.replace('\\', '')
    if old_flat != new_flat:
        raise ValueError(f'translated text changed in {context}')
    source_line_count = sum((len(group) for group in source_groups))
    new_groups, _ = B.parse_marked(new_target)
    output_line_count = sum((len(group) for group in new_groups))
    total_width = B.visible_width(new_flat)
    if output_line_count < source_line_count:
        raise ValueError(f'Japanese visual line count was reduced in {context}')
    if total_width <= source_line_count * MAX_LINE and output_line_count != source_line_count:
        raise ValueError(f'unnecessary extra visual line in {context}')
    widths = [B.visible_width(line) for group in new_groups for line in group]
    if max(widths, default=0) > MAX_LINE:
        raise ValueError(f'line exceeds {MAX_LINE} units in {context}: {max(widths)}')
    cuts = Counter()
    for group in new_groups:
        for left, right in zip(group, group[1:]):
            tokens = B.tokenize(left) + B.tokenize(right)
            cut = len(B.tokenize(left))
            if 0 < cut < len(tokens):
                cuts[B.punctuation_tier(tokens, cut)] += 1
    return (source_line_count, output_line_count, max(widths, default=0), cuts)

def verify_binary_and_layout(source_members, old_members, new_members, kind: str):
    reports = Counter()
    max_width = 0
    cut_counts = Counter()
    alias_slots = set()
    alias_refs = 0
    internal_keys = 0
    changed_members = []
    verified_layout_slots = set()
    visible_reference_count = 0
    binaries = [name for name in source_members if name.startswith('script/') and name.endswith('.bin')]
    for binary_name in binaries:
        sid = Path(binary_name).stem.removeprefix('script_')
        if sid == 'script':
            sid = 'root'
        source_ops = B.decode_ops(source_members[binary_name])
        old_ops = B.decode_ops(old_members[binary_name])
        new_ops = B.decode_ops(new_members[binary_name])
        if len(source_ops) != len(old_ops) or len(source_ops) != len(new_ops):
            raise ValueError(f'script instruction count changed: {binary_name}')
        source_pool_name = B.script_member_name(sid, 'txt')
        old_pool_name = source_pool_name
        new_pool_name = source_pool_name
        source_pool = G.decode_script_pool(source_members[source_pool_name])
        old_pool = G.decode_script_pool(old_members[old_pool_name])
        new_pool = G.decode_script_pool(new_members[new_pool_name])
        visible = set()
        internal = set()
        visible_positions = []
        changed_positions = []
        for op_index, (source_op, old_op, new_op) in enumerate(zip(source_ops, old_ops, new_ops)):
            if source_op[0] != 514:
                if source_op != old_op or source_op != new_op:
                    raise ValueError(f'non-string bytecode changed in {binary_name}:{op_index}')
                continue
            if op_index + 1 >= len(source_ops):
                continue
            next_source = source_ops[op_index + 1]
            is_visible = next_source[0] == 65540 and next_source[1] in B.DISPLAY_TYPES
            if is_visible:
                visible.add(source_op[1])
                visible_positions.append((op_index, source_op[1]))
            else:
                internal.add(source_op[1])
                if source_op[1] >= len(source_pool) or new_pool[source_op[1]] != source_pool[source_op[1]]:
                    raise ValueError(f'internal resource key differs from source: {binary_name}:{source_op[1]}')
            if old_op[0] != 514 or old_op[1] != source_op[1]:
                raise ValueError(f'source script binary unexpectedly changed before repair: {binary_name}')
            if new_op[0] != 514:
                raise ValueError(f'string opcode changed in {binary_name}:{op_index}')
            if new_op[1] != source_op[1]:
                if not is_visible:
                    raise ValueError(f'internal resource reference was remapped: {binary_name}:{op_index}')
                changed_positions.append((op_index, source_op[1], new_op[1]))
                alias_refs += 1
                alias_slots.add((sid, source_op[1]))
                if new_op[1] >= len(new_pool):
                    raise ValueError(f'remapped pool index is out of range: {binary_name}:{new_op[1]}')
                if source_op[1] >= len(source_pool) or source_op[1] >= len(new_pool):
                    raise ValueError(f'source alias key out of range: {binary_name}:{source_op[1]}')
                if new_pool[source_op[1]] != source_pool[source_op[1]]:
                    raise ValueError(f'Japanese internal key not restored: {binary_name}:{source_op[1]}')
                if not new_pool[new_op[1]]:
                    raise ValueError(f'translated display copy is empty: {binary_name}:{new_op[1]}')
                internal_keys += 1
            elif new_op[1] != source_op[1]:
                raise ValueError(f'non-display string reference unexpectedly changed: {binary_name}:{op_index}')
        alias_index_set = visible & internal
        changed_old_indexes = {old for _, old, _ in changed_positions}
        if changed_old_indexes != alias_index_set:
            if not changed_old_indexes.issubset(alias_index_set):
                raise ValueError(f'unexpected alias remap in {binary_name}')
        for op_index, old_idx in visible_positions:
            new_idx = new_ops[op_index][1]
            if old_idx >= len(old_pool) or new_idx >= len(new_pool):
                raise ValueError(f'visible pool index out of range: {binary_name}:{op_index}')
            source_text = source_pool[old_idx]
            previous_text = old_pool[old_idx]
            translated_text = new_pool[new_idx]
            src_lines, out_lines, width, tiers = verify_soft_lines(source_text, previous_text, translated_text, f'{kind}:{binary_name}:{op_index}')
            visible_reference_count += 1
            layout_key = (sid, old_idx, new_idx)
            if layout_key not in verified_layout_slots:
                verified_layout_slots.add(layout_key)
                reports['display_text_slots'] += 1
                reports['source_visual_lines'] += src_lines
                reports['output_visual_lines'] += out_lines
                max_width = max(max_width, width)
                cut_counts.update(tiers)
        if source_members[binary_name] != new_members[binary_name]:
            changed_members.append(binary_name)
    return {'visible_references': visible_reference_count, 'unique_display_text_slots': reports['display_text_slots'], 'source_visual_lines': reports['source_visual_lines'], 'output_visual_lines': reports['output_visual_lines'], 'max_line_width': max_width, 'actual_punctuation_cuts': {'sentence': cut_counts.get(0, 0), 'clause': cut_counts.get(1, 0), 'pause': cut_counts.get(2, 0), 'in_sentence_fallback': cut_counts.get(3, 0)}, 'shared_indices_remapped': len(alias_slots), 'visible_references_remapped': alias_refs, 'internal_alias_checks': internal_keys, 'changed_script_bins': changed_members}

def main():
    source_cmp_raw = (WORK / 'dec' / 'PCSG00367' / 'cmp.psarc').read_bytes()
    source_update_raw = (WORK / 'dec_update' / 'PCSG00367' / 'patch01.psarc').read_bytes()
    source_cmp_parsed = G.parse_psarc(source_cmp_raw)
    source_cmp_map = {item.name: item.data for item in source_cmp_parsed['members']}
    source_update_parsed = G.parse_psarc(source_update_raw)
    source_update_map = {item.name: item.data for item in source_update_parsed['members']}
    with zipfile.ZipFile(PACKAGE_IN) as archive:
        old_cmp_parsed = G.parse_psarc(archive.read('app/PCSG00367/cmp.psarc'))
        old_cmp_map = {item.name: item.data for item in old_cmp_parsed['members']}
        old_update_parsed = G.parse_psarc(archive.read('patch/PCSG00367/patch01.psarc'))
        old_update_map = {item.name: item.data for item in old_update_parsed['members']}
        old_ctitle = archive.read('app/PCSG00367/system/ctitle.csv')
        old_font = archive.read('app/PCSG00367/font/FOT-AnitoStd-M.otf')
        old_eboot = archive.read('app/PCSG00367/eboot.bin')
    outputs = []
    overall = {'source_packages': {'base_pkg': {'bytes': (WORK / 'game.pkg').stat().st_size, 'sha256': G.sha256(WORK / 'game.pkg')}, 'update_pkg': {'bytes': (WORK / 'update.pkg').stat().st_size, 'sha256': G.sha256(WORK / 'update.pkg')}, 'preserved_eboot': {'bytes': len(old_eboot), 'sha256': sha256(old_eboot)}}, 'runtime_tested': False, 'zip_crc_and_manifest': 'passed', 'source_character_gxts': {}, 'releases': []}
    for kind, suffix in [('repatch', 'PSV原生rePatch版'), ('vita3k', 'Vita3K覆盖版')]:
        path = RELEASE_DIR / f'{STEM}_{suffix}.zip'
        result = verify_archive_package(path, kind)
        new_cmp_parsed = G.parse_psarc(result['cmp_raw'])
        new_cmp_map = {item.name: item.data for item in new_cmp_parsed['members']}
        new_update_parsed = G.parse_psarc(result['update_raw'])
        new_update_map = {item.name: item.data for item in new_update_parsed['members']}
        if set(source_cmp_map) != set(new_cmp_map) or set(source_update_map) != set(new_update_map):
            raise ValueError(f'PSARC member set changed in {path}')
        if not new_cmp_parsed['path_md5_valid'] or not new_update_parsed['path_md5_valid']:
            raise ValueError(f'PSARC path hash failed in {path}')
        if result['font'] != old_font:
            raise ValueError(f'font changed unexpectedly in {path}')
        if kind == 'vita3k' and result['eboot'] != old_eboot:
            raise ValueError(f'Vita3K EBOOT changed unexpectedly in {path}')
        if new_cmp_map['system/chara.csv'] != source_cmp_map['system/chara.csv']:
            raise ValueError(f'character table changed in {path}')
        if new_cmp_map['system/image.csv'] != source_cmp_map['system/image.csv']:
            raise ValueError(f'image lookup table changed in {path}')
        gxt_results = {}
        for name, original in source_update_map.items():
            if name.startswith('character/'):
                same = new_update_map.get(name) == original
                gxt_results[name] = same
                if not same:
                    raise ValueError(f'original update sprite changed: {name}')
        overall['source_character_gxts'] = gxt_results
        layout_main = verify_binary_and_layout(source_cmp_map, old_cmp_map, new_cmp_map, f'{kind}:base')
        output_layouts = [layout_main]
        update_ids = {Path(name).stem.removeprefix('script_') for name in source_update_map if name.startswith('script/') and name.endswith('.txt')}
        update_visible_count = 0
        update_unique_slots = set()
        update_source_lines = 0
        update_output_lines = 0
        update_max_width = 0
        update_cuts = Counter()
        for script_id in sorted(update_ids, key=int):
            binary_name = B.script_member_name(script_id, 'bin')
            source_pool_name = B.script_member_name(script_id, 'txt')
            source_ops = B.decode_ops(source_cmp_map[binary_name])
            new_ops = B.decode_ops(new_cmp_map[binary_name])
            source_pool = G.decode_script_pool(source_update_map[source_pool_name])
            old_pool = G.decode_script_pool(old_update_map[source_pool_name])
            new_pool = G.decode_script_pool(new_update_map[source_pool_name])
            for op_index, source_op in enumerate(source_ops):
                if source_op[0] != 514 or op_index + 1 >= len(source_ops):
                    continue
                next_op = source_ops[op_index + 1]
                if next_op[0] != 65540 or next_op[1] not in B.DISPLAY_TYPES:
                    continue
                new_idx = new_ops[op_index][1]
                src_lines, out_lines, width, tiers = verify_soft_lines(source_pool[source_op[1]], old_pool[source_op[1]], new_pool[new_idx], f'{kind}:update:{script_id}:{op_index}')
                update_visible_count += 1
                layout_key = (script_id, source_op[1], new_idx)
                if layout_key not in update_unique_slots:
                    update_unique_slots.add(layout_key)
                    update_source_lines += src_lines
                    update_output_lines += out_lines
                    update_max_width = max(update_max_width, width)
                    update_cuts.update(tiers)
        layout_main['update_overlay'] = {'visible_references': update_visible_count, 'unique_display_text_slots': len(update_unique_slots), 'source_visual_lines': update_source_lines, 'output_visual_lines': update_output_lines, 'max_line_width': update_max_width, 'punctuation_cuts': {'sentence': update_cuts.get(0, 0), 'clause': update_cuts.get(1, 0), 'pause': update_cuts.get(2, 0), 'in_sentence_fallback': update_cuts.get(3, 0)}}
        src_ctitle = (WORK / 'dec' / 'PCSG00367' / 'system' / 'ctitle.csv').read_bytes()
        src_text = src_ctitle.decode('utf-16-le', 'strict').lstrip('\ufeff')
        old_text = old_ctitle.decode('utf-16-le', 'strict').lstrip('\ufeff')
        new_text = result['ctitle'].decode('utf-16-le', 'strict').lstrip('\ufeff')
        source_rows = list(csv.reader(io.StringIO(src_text)))
        old_rows = list(csv.reader(io.StringIO(old_text)))
        new_rows = list(csv.reader(io.StringIO(new_text)))
        ctitle_max = 0
        ctitle_lines = 0
        for row_index, (srow, orow, nrow) in enumerate(zip(source_rows, old_rows, new_rows)):
            for col in range(1, min(3, len(srow))):
                src_line_count, out_line_count, width, _ = verify_soft_lines(srow[col], orow[col], nrow[col], f'{kind}:ctitle:{row_index}:{col}')
                ctitle_lines += out_line_count
                ctitle_max = max(ctitle_max, width)
        outputs.append({'path': str(path), 'bytes': result['bytes'], 'sha256': result['sha256'], 'member_count': result['member_count'], 'line_layout': layout_main, 'ctitle_fields': len(source_rows) * 2, 'ctitle_lines': ctitle_lines, 'ctitle_max_line_width': ctitle_max, 'sprite_files_verified': len(gxt_results)})
    overall['releases'] = outputs
    audit_path = WORK / 'repair_acceptance_20261202.json'
    audit_path.write_text(json.dumps(overall, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(overall, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
