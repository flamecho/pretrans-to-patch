"""Build uniform, enlarged dialogue and nameplate sizes without added pagination."""
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import copy
import json
import zipfile
import UnityPy
from repair_volonte_runtime_size import ROOT, WORK, PREFIX, BODIES, FONT_ID, PAGINATOR_IDS, clone_object, execute_size_consumer, sha
from unity_addressables_catalog import patch_catalog
from volonte_capacity import measure
from volonte_ui import NAMES
NAME_FONT_ID = 1862795265
NAME_SIZE = 42

def prune_preloads(tree, removed):
    old = tree['m_PreloadTable']
    indices = [0]
    new = []
    for pointer in old:
        if pointer['m_FileID'] != 0 or pointer['m_PathID'] not in removed:
            new.append(pointer)
        indices.append(len(new))

    def visit(value):
        if isinstance(value, dict):
            if 'preloadIndex' in value and 'preloadSize' in value:
                start, size = (value['preloadIndex'], value['preloadSize'])
                value['preloadIndex'] = indices[start]
                value['preloadSize'] = indices[start + size] - indices[start]
            for item in value.values():
                visit(item)
        elif isinstance(value, (tuple, list)):
            for item in value:
                visit(item)
    visit(tree)
    tree['m_PreloadTable'] = new

def main():
    capacity = measure()
    size = capacity['chosen_font_size']
    assert size > 40 and capacity['chosen_scan']['overflow_pages'] == 0
    with zipfile.ZipFile(WORK / 'repair_v0.7.0.zip') as z:
        assert z.testzip() is None
        payload = {n[len(PREFIX):]: z.read(n) for n in z.namelist() if n.startswith(PREFIX)}
        other = {n: z.read(n) for n in z.namelist() if not n.startswith(PREFIX)}
    printer = next((n for n in payload if 'naninovel-textprinters_' in n))
    env = UnityPy.load(payload[printer])
    objects = {o.path_id: o for o in env.objects}
    trees = {pid: o.read_typetree() for pid, o in objects.items() if o.type.name in ('MonoBehaviour', 'AssetBundle', 'GameObject')}
    before = {pid: o.get_raw_data() for pid, o in objects.items()}
    changed = set()
    font_tree = copy.deepcopy(trees[FONT_ID])
    font_tree['m_Name'] = 'WenKaiDialogueUniformPages'
    font_tree['Sizes'] = [size, -1, size, size]
    objects[FONT_ID].save_typetree(font_tree)
    changed.add(FONT_ID)
    panels = {t['revealableText']['m_PathID']: (pid, t) for pid, t in trees.items() if t.get('revealableText', {}).get('m_PathID') in BODIES}
    body_audit, name_audit = ([], [])
    source_name_font = None
    for body, role in BODIES.items():
        body_tree = copy.deepcopy(trees[body])
        fields = ('m_fontSize', 'm_fontSizeBase', 'm_enableAutoSizing', 'm_fontSizeMin', 'm_fontSizeMax', 'm_overflowMode')
        previous = {k: body_tree[k] for k in fields}
        body_tree.update(m_fontSize=float(size), m_fontSizeBase=float(size), m_enableAutoSizing=0, m_fontSizeMin=float(size), m_fontSizeMax=float(size), m_overflowMode=0)
        objects[body].save_typetree(body_tree)
        changed.add(body)
        go_id = body_tree['m_GameObject']['m_PathID']
        go = copy.deepcopy(trees[go_id])
        go['m_Component'] = [c for c in go['m_Component'] if c['component']['m_PathID'] not in PAGINATOR_IDS]
        objects[go_id].save_typetree(go)
        changed.add(go_id)
        panel_id, panel = panels[body]
        panel = copy.deepcopy(panel)
        entry = next((c for c in panel['fontChangeConfiguration'] if c['Object']['m_PathID'] != go_id))
        source_name_font = entry['FontSizes']['m_PathID']
        entry['FontSizes'] = {'m_FileID': 0, 'm_PathID': NAME_FONT_ID}
        objects[panel_id].save_typetree(panel)
        changed.add(panel_id)
        name_id = next((pid for pid, t in trees.items() if t.get('m_GameObject', {}).get('m_PathID') == entry['Object']['m_PathID'] and 'm_fontSize' in t))
        name = copy.deepcopy(trees[name_id])
        previous_name = {k: name[k] for k in fields}
        name.update(m_fontSize=float(NAME_SIZE), m_fontSizeBase=float(NAME_SIZE), m_enableAutoSizing=0, m_fontSizeMin=float(NAME_SIZE), m_fontSizeMax=float(NAME_SIZE), m_enableWordWrapping=0)
        objects[name_id].save_typetree(name)
        changed.add(name_id)
        body_audit.append({'role': role, 'object': body, 'previous': previous, 'target': {k: body_tree[k] for k in fields}})
        name_audit.append({'role': role, 'object': name_id, 'previous': previous_name, 'target': {k: name[k] for k in fields}, 'single_line': True, 'original_nameplate_geometry_preserved': True})
    name_font = copy.deepcopy(trees[source_name_font])
    name_font['m_Name'] = 'WenKaiNameplateUniform42'
    name_font['Sizes'] = [NAME_SIZE, -1, NAME_SIZE, NAME_SIZE]
    clone_object(objects[source_name_font], NAME_FONT_ID, name_font)
    for paginator in PAGINATOR_IDS:
        obj = objects[paginator]
        del obj.assets_file.objects[paginator]
    preloads = []
    for pid, tree in trees.items():
        if objects[pid].type.name != 'AssetBundle':
            continue
        tree = copy.deepcopy(tree)
        prune_preloads(tree, set(PAGINATOR_IDS))
        for prefab, info in tree['m_Container']:
            current = tree['m_PreloadTable'][info['preloadIndex']:info['preloadIndex'] + info['preloadSize']]
            ids = {p['m_PathID'] for p in current if p['m_FileID'] == 0}
            if ids.intersection(BODIES):
                assert NAME_FONT_ID not in ids
                info['preloadIndex'] = len(tree['m_PreloadTable'])
                tree['m_PreloadTable'].extend(current + [{'m_FileID': 0, 'm_PathID': NAME_FONT_ID}])
                info['preloadSize'] = len(current) + 1
                preloads.append({'prefab': prefab, 'name_font_added': NAME_FONT_ID})
        objects[pid].save_typetree(tree)
        changed.add(pid)
    assert len(preloads) == 2
    result = next(iter(env.files.values())).save(packer='original')
    loaded = {o.path_id: o for o in UnityPy.load(result).objects}
    assert set(loaded) == set(objects) - set(PAGINATOR_IDS) | {NAME_FONT_ID}
    for pid, raw in before.items():
        if pid not in changed and pid not in PAGINATOR_IDS:
            assert loaded[pid].get_raw_data() == raw, pid
    native = (WORK / 'native_effective/main.flat').read_bytes()
    cpu = []
    for role, values, default in (('body', [size, -1, size, size], size), ('nameplate', [NAME_SIZE, -1, NAME_SIZE, NAME_SIZE], NAME_SIZE)):
        for label, index in (('small', 0), ('default', -1), ('large', 2), ('extra_large', 3)):
            applied = execute_size_consumer(native, values, default, index)
            assert applied == default
            cpu.append({'role': role, 'setting': label, 'actual_font_size': applied})
    payload[printer] = result
    catalog = 'Data/StreamingAssets/aa/catalog.json'
    payload[catalog], catalog_proof = patch_catalog((WORK / 'resources' / catalog).read_bytes(), payload, {n: (WORK / 'resources' / n).read_bytes() for n in payload if n.endswith('.bundle')})
    proof = {'source_version': '0.7.0', 'patch_version': '0.8.0', 'dialogue_font_size': size, 'original_visible_font_size': 40, 'enlargement_over_original': size / 40, 'nameplate_font_size': NAME_SIZE, 'capacity': capacity, 'body_changes': body_audit, 'nameplate_changes': name_audit, 'font_size_setting_paths': cpu, 'new_name_font_asset': NAME_FONT_ID, 'removed_paginator_objects': list(PAGINATOR_IDS), 'native_pagination_removed': True, 'geometry_and_dialogue_scripts_preserved': True, 'preload_dependencies': preloads, 'unchanged_existing_objects': len(before) - len(changed) - len(PAGINATOR_IDS), 'runtime_tested': False}
    report = json.loads(other['校验报告.json'])
    report['patch_version'] = '0.8.0'
    report['previous_runtime_dialogue_size_fix'] = report.pop('runtime_dialogue_size_fix', None)
    report['uniform_page_layout_fix'] = proof
    report['addressables_catalog_repair'] = catalog_proof
    report['notes'] = [n for n in report['notes'] if '60' not in n and 'RevealPaginator' not in n]
    report['notes'].append(f'2026-11-22：按全部完整打印命令及10字姓名上限核算，普通对白统一{size}号，名札42号；撤除上一版额外分页，保留原生换行。')
    other['校验报告.json'] = json.dumps(report, ensure_ascii=False, indent=2).encode('utf-8')
    other['实际对白字号修复.json'] = json.dumps(proof, ensure_ascii=False, indent=2).encode('utf-8')
    other['安装说明.txt'] = f"{_ptp_config.value('text_data_c0301d7716')}{size}{_ptp_config.value('text_data_62f2914487')}".encode('utf-8')
    other['SHA256SUMS.txt'] = ''.join((sha(b) + '  ' + PREFIX + n + '\n' for n, b in payload.items())).encode('ascii')
    output = WORK / 'repair_v0.8.0.zip'
    with zipfile.ZipFile(output, 'x', zipfile.ZIP_DEFLATED) as z:
        for n, b in payload.items():
            z.writestr(PREFIX + n, b)
        for n, b in other.items():
            z.writestr(n, b)
    with zipfile.ZipFile(output) as z:
        assert z.testzip() is None
        assert all((z.read(PREFIX + n) == b for n, b in payload.items()))
    proof['zip_sha256'] = sha(output.read_bytes())
    (WORK / 'requested_uniform_build_verification.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'output': str(output), 'font_size': size, 'name_size': NAME_SIZE, 'native_paths': cpu, 'zip_sha256': proof['zip_sha256']}, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
