"""Fix the real Dialogue2/Dialogue3 text and their native font-size/paging consumers."""
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import copy
import hashlib
import json
import struct
import zipfile
import UnityPy
from unity_addressables_catalog import patch_catalog
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_X19, UC_ARM64_REG_X20, UC_ARM64_REG_X21, UC_ARM64_REG_X29, UC_ARM64_REG_SP, UC_ARM64_REG_S0, UC_ARM64_REG_PC, UC_ARM64_REG_LR, UC_ARM64_REG_CPACR_EL1
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_39a956e3d0')
PREFIX = 'atmosphere/contents/0100B1C01E09C000/romfs/'
BODIES = {-5356106797894986303: 'Dialogue2', -2599164453571247021: 'Dialogue3'}
WRONG_PREVIOUS = (-6498413229978309178, -6133769363328790633)
FONT_ID = 1862729729
PAGINATOR_IDS = (1862729730, 1862729731)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def clone_object(template, pid, tree):
    assert pid not in template.assets_file.objects
    obj = copy.copy(template)
    obj.path_id = pid
    obj.data = template.get_raw_data()
    template.assets_file.objects[pid] = obj
    obj.save_typetree(tree)
    return obj

def execute_size_consumer(native, sizes, default, index):
    """Run the actual FontChanger apply-size core, stubbing only managed helpers."""
    u = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    for page, length in [(25718784, 8192), (68481024, 4096), (27713536, 4096), (32206848, 4096), (48263168, 4096), (1342177280, 65536)]:
        u.mem_map(page, length)
    u.mem_write(25718784, native[25718784:25726976])
    for address in (27716432, 32207840, 48264080):
        u.mem_write(address, bytes.fromhex('c0035fd6'))
    arena = 1342177280
    config, font, arr, defaults, closure, text = [arena + i * 4096 for i in range(6)]
    u.mem_write(config + 32, struct.pack('<Q', font))
    u.mem_write(config + 48, struct.pack('<Q', defaults))
    u.mem_write(font + 24, struct.pack('<Q', arr))
    u.mem_write(arr + 24, struct.pack('<I', len(sizes)))
    u.mem_write(arr + 32, struct.pack('<4i', *sizes))
    u.mem_write(closure, struct.pack('<i', index))
    u.mem_write(68482736, struct.pack('<Q', arena + 32768))
    u.mem_write(68482728, struct.pack('<Q', arena + 32768))
    for reg, value in [(UC_ARM64_REG_X20, config), (UC_ARM64_REG_X19, text), (UC_ARM64_REG_X21, closure), (UC_ARM64_REG_X29, arena + 61440), (UC_ARM64_REG_SP, arena + 57344)]:
        u.reg_write(reg, value)
    u.reg_write(UC_ARM64_REG_CPACR_EL1, 3 << 20)
    values = []

    def hook(uc, address, size, userdata):
        if address == 27716432:
            uc.reg_write(UC_ARM64_REG_X0, 1)
            uc.reg_write(UC_ARM64_REG_PC, uc.reg_read(UC_ARM64_REG_LR))
        elif address == 32207840:
            uc.reg_write(UC_ARM64_REG_X0, default)
            uc.reg_write(UC_ARM64_REG_PC, uc.reg_read(UC_ARM64_REG_LR))
        elif address == 48264080:
            values.append(struct.unpack('<f', struct.pack('<I', uc.reg_read(UC_ARM64_REG_S0)))[0])
            uc.emu_stop()
    u.hook_add(UC_HOOK_CODE, hook)
    u.emu_start(25722136, 48264084, count=150)
    assert len(values) == 1
    return values[0]

def build():
    with zipfile.ZipFile(WORK / 'repair_v0.6.1.zip') as z:
        payload = {n[len(PREFIX):]: z.read(n) for n in z.namelist() if n.startswith(PREFIX)}
        other = {n: z.read(n) for n in z.namelist() if not n.startswith(PREFIX)}
    printer_name, = [n for n in payload if '/naninovel-textprinters_' in n]
    original_blob = payload[printer_name]
    env = UnityPy.load(original_blob)
    objects = {o.path_id: o for o in env.objects}
    source_raw = {pid: o.get_raw_data() for pid, o in objects.items()}
    scripts = {o.path_id: o.read_typetree().get('m_ClassName') for o in env.objects if o.type.name == 'MonoScript'}
    trees = {o.path_id: o.read_typetree() for o in env.objects if o.type.name in ('MonoBehaviour', 'GameObject', 'AssetBundle')}
    panels = {}
    for pid, d in trees.items():
        if 'revealableText' in d and d['revealableText']['m_PathID'] in BODIES:
            panels[d['revealableText']['m_PathID']] = (pid, d)
    assert set(panels) == set(BODIES)
    source_font_ids = set()
    for body, (_, panel) in panels.items():
        body_go = trees[body]['m_GameObject']['m_PathID']
        entry, = [c for c in panel['fontChangeConfiguration'] if c['Object']['m_PathID'] == body_go]
        source_font_ids.add(entry['FontSizes']['m_PathID'])
    source_font_id, = source_font_ids
    source_font = trees[source_font_id]
    assert source_font['Sizes'] == [25, -1, 40, 45]
    new_sizes = [38, -1, 60, 68]
    font_tree = copy.deepcopy(source_font)
    font_tree['m_Name'] = 'WenKaiDialogueSizes_1_5x'
    font_tree['Sizes'] = new_sizes
    clone_object(objects[source_font_id], FONT_ID, font_tree)
    paginator_source_id = next((pid for pid, d in trees.items() if scripts.get(d.get('m_Script', {}).get('m_PathID')) == 'RevealPaginator'))
    changed = set()
    additions = {}
    audit = []
    for (body, role), paginator_id in zip(BODIES.items(), PAGINATOR_IDS):
        d = copy.deepcopy(trees[body])
        assert d['m_fontSize'] == d['m_fontSizeBase'] == 40
        assert d['m_enableAutoSizing'] == 1 and d['m_fontSizeMax'] == 40
        before = {k: d[k] for k in ('m_fontSize', 'm_fontSizeBase', 'm_enableAutoSizing', 'm_fontSizeMin', 'm_fontSizeMax', 'm_overflowMode')}
        d.update(m_fontSize=60.0, m_fontSizeBase=60.0, m_enableAutoSizing=0, m_fontSizeMin=30.0, m_fontSizeMax=60.0, m_overflowMode=5)
        assert d['m_enableWordWrapping'] == 1
        objects[body].save_typetree(d)
        changed.add(body)
        body_go = d['m_GameObject']['m_PathID']
        go = copy.deepcopy(trees[body_go])
        go['m_Component'].append({'component': {'m_FileID': 0, 'm_PathID': paginator_id}})
        objects[body_go].save_typetree(go)
        changed.add(body_go)
        paginator = copy.deepcopy(trees[paginator_source_id])
        paginator['m_GameObject']['m_PathID'] = body_go
        paginator['text']['m_PathID'] = body
        clone_object(objects[paginator_source_id], paginator_id, paginator)
        panel_id, panel = panels[body]
        panel = copy.deepcopy(panel)
        entry, = [c for c in panel['fontChangeConfiguration'] if c['Object']['m_PathID'] == body_go]
        entry['FontSizes']['m_PathID'] = FONT_ID
        objects[panel_id].save_typetree(panel)
        changed.add(panel_id)
        additions[body] = (FONT_ID, paginator_id)
        audit.append({'role': role, 'text_object': body, 'game_object': body_go, 'panel_object': panel_id, 'source': before, 'target': {k: d[k] for k in before}, 'paginator_object': paginator_id, 'native_paginator_script': scripts[paginator['m_Script']['m_PathID']]})
    for pid in WRONG_PREVIOUS:
        d = copy.deepcopy(trees[pid])
        assert d['m_fontSize'] == d['m_fontSizeBase'] == 72
        d['m_fontSize'] = d['m_fontSizeBase'] = 40.0
        objects[pid].save_typetree(d)
        changed.add(pid)
    preload_audit = []
    for pid, d in trees.items():
        if objects[pid].type.name != 'AssetBundle':
            continue
        d = copy.deepcopy(d)
        for prefab, info in d['m_Container']:
            old = d['m_PreloadTable'][info['preloadIndex']:info['preloadIndex'] + info['preloadSize']]
            old_ids = {p['m_PathID'] for p in old if p['m_FileID'] == 0}
            extra = []
            for body, ids in additions.items():
                if body in old_ids:
                    extra.extend((q for q in ids if q not in old_ids and q not in extra))
            if extra:
                info['preloadIndex'] = len(d['m_PreloadTable'])
                d['m_PreloadTable'].extend(old + [{'m_FileID': 0, 'm_PathID': q} for q in extra])
                info['preloadSize'] = len(old) + len(extra)
                preload_audit.append({'prefab': prefab, 'added_objects': extra})
        if preload_audit:
            objects[pid].save_typetree(d)
            changed.add(pid)
    assert len(preload_audit) == 2
    result = next(iter(env.files.values())).save(packer='original')
    check = {o.path_id: o for o in UnityPy.load(result).objects}
    assert set(check) == set(objects) | {FONT_ID, *PAGINATOR_IDS}
    for pid, raw in source_raw.items():
        if pid not in changed:
            assert check[pid].get_raw_data() == raw, pid
    assert check[FONT_ID].read_typetree()['Sizes'] == new_sizes
    for row in audit:
        d = check[row['text_object']].read_typetree()
        assert all((d[k] == v for k, v in row['target'].items()))
        go = check[row['game_object']].read_typetree()
        assert any((c['component']['m_PathID'] == row['paginator_object'] for c in go['m_Component']))
        assert check[row['paginator_object']].read_typetree()['text']['m_PathID'] == row['text_object']
    native = (WORK / 'native_effective/main.flat').read_bytes()
    cpu = []
    for label, index in [('small', 0), ('default', -1), ('large', 2), ('extra_large', 3)]:
        before = execute_size_consumer(native, source_font['Sizes'], 40, index)
        after = execute_size_consumer(native, new_sizes, 60, index)
        expected = 60 if index == -1 else new_sizes[index]
        assert after == expected and abs(after - before * 1.5) <= 0.5
        cpu.append({'setting': label, 'native_before': before, 'native_after': after})
    payload[printer_name] = result
    catalog = 'Data/StreamingAssets/aa/catalog.json'
    payload[catalog], catalog_proof = patch_catalog((WORK / 'resources' / catalog).read_bytes(), payload, {n: (WORK / 'resources' / n).read_bytes() for n in payload if n.endswith('.bundle')})
    proof = {'previous_candidate': '0.6.1', 'previous_runtime_feedback': '2026-11-22用户确认对白字号无变化', 'root_cause': '上次只改FullscreenPrinter2/Ending；实际Dialogue2/Dialogue3仍40并开启20至40自动缩字。', 'visible_previous_default_font_size': 40, 'multiplier': 1.5, 'new_default_font_size': 60, 'font_size_scope': '真实普通对白，不缩小文字去适应整页。', 'body_changes': audit, 'dedicated_font_sizes': new_sizes, 'font_size_asset': FONT_ID, 'original_nameplate_font_sizes_preserved': True, 'native_paging': '复用同bundle原有RevealPaginator组件与Page溢出模式，保留文字框几何与原生命令/点击逻辑。', 'preload_dependencies': preload_audit, 'unchanged_source_objects': len(source_raw) - len(changed), 'isolated_native_font_size_checks': cpu, 'runtime_tested': False}
    report = json.loads(other['校验报告.json'])
    report['patch_version'] = '0.7.0'
    report['superseded_wrong_size_claim'] = report.pop('dialogue_size_request', None)
    for row in report.get('tmp_consumer_repair', []):
        if row['object'] in WRONG_PREVIOUS:
            for field in ('m_fontSize', 'm_fontSizeBase'):
                row['fields'].pop(field, None)
            row['body_role'] = None
            row['previous_wrong_enlargement_reverted'] = True
    report['runtime_dialogue_size_fix'] = proof
    report['addressables_catalog_repair'] = catalog_proof
    report['notes'] = [n for n in report['notes'] if '48' not in n and '两个日文正文打印器' not in n]
    report['notes'].append('2026-11-22：改真正Dialogue2/Dialogue3为40×1.5=60，关闭缩字，并接入原有RevealPaginator；命名字号表不与名札共享。')
    other['校验报告.json'] = json.dumps(report, ensure_ascii=False, indent=2).encode('utf-8')
    other['字体引用与字号修复.json'] = json.dumps(report['tmp_consumer_repair'], ensure_ascii=False, indent=2).encode('utf-8')
    other['实际对白字号修复.json'] = json.dumps(proof, ensure_ascii=False, indent=2).encode('utf-8')
    other['安装说明.txt'] = _ptp_config.value('text_data_7202209145').encode('utf-8')
    other['SHA256SUMS.txt'] = ''.join((sha(b) + '  ' + PREFIX + n + '\n' for n, b in payload.items())).encode('ascii')
    output = WORK / 'repair_v0.7.0.zip'
    with zipfile.ZipFile(output, 'x', zipfile.ZIP_DEFLATED) as z:
        for n, b in payload.items():
            z.writestr(PREFIX + n, b)
        for n, b in other.items():
            z.writestr(n, b)
    with zipfile.ZipFile(output) as z:
        assert z.testzip() is None
        assert all((z.read(PREFIX + n) == b for n, b in payload.items()))
    proof['zip_sha256'] = sha(output.read_bytes())
    (WORK / 'repair_v070_native_verification.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2), encoding='utf-8')
    print(output, 'ordinary bodies', len(audit), 'native size checks', cpu, proof['zip_sha256'], flush=True)
if __name__ == '__main__':
    build()
