"""Read-only audit of all 15 Common Chapter 1-3 interlude gates."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
import csv
import hashlib
import io
import json
import re
import struct
import sys
import zipfile
from bisect import bisect_right
from pathlib import Path
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'pydeps'), str(WORK / 'tools312'), str(WORK)]
import project_context as project
import UnityPy
import native_evidence as native
import capstone
BUILD = WORK / 'build_v030_chart_restore_20261212'
RECEIPT = json.loads((BUILD / 'revision_receipt.json').read_text(encoding='utf-8'))
PATCH = Path(RECEIPT['zip'])
PREFIX = 'atmosphere/contents/01007FF023A0E000/romfs/'
FLOW = 'Data/StreamingAssets/Setting/STORYFLOW.csv'
SELECTORS = [['1404', '1405', '1406', '1407', '1408'], ['1200', '1201', '1417', '1418', '1419'], ['1206', '1207', '1208', '1209', '1210']]

def sha(data):
    return hashlib.sha256(data).hexdigest()

def csv_rows(data):
    return list(csv.reader(io.StringIO(data.decode('utf-8-sig'), newline='')))
mounted = project.mounted_source()
originals = {}
identity = {}
try:
    for kind in ('base', 'update'):
        _, _, view, files, info = mounted[kind]
        originals[kind] = view.read(*files[FLOW])
        identity[kind] = {'title_id': f"{info['title_id']:016X}", 'version': info['version'], 'storyflow_sha256': sha(originals[kind])}
    assert originals['base'] == originals['update']
    assert originals['update'] == (WORK / 'update' / FLOW).read_bytes()
finally:
    for entry in mounted.values():
        entry[0].f.close()
flow = {row[2]: (i, row) for i, row in enumerate(csv_rows(originals['update']), 1) if len(row) >= 4}
events = []
sources = list((WORK / 'update/Data/StreamingAssets/Script').glob('*.h'))
flag_references = {}
for path in sources:
    for lineno, line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), 1):
        match = re.match('\\s*FLAG_ON\\s*\\(\\s*(\\d+)\\s*\\)', line)
        if match:
            flag_references.setdefault(match.group(1), []).append({'script': path.name, 'line': lineno, 'text': line.strip()})
for chapter in range(1, 4):
    for role in range(5):
        event = f'EV90{chapter}-00{role}'
        rowno, row = flow[event]
        endings = [f'{400 + role * 3 + i:04d}' for i in range(3)]
        selected = SELECTORS[chapter - 1][role]
        expected = f"IF( {' || '.join(endings)} ) && IF( {selected} )"
        assert row[3] == expected
        assert row[1] == '●'
        for flag in endings:
            refs = flag_references[flag]
            assert len(refs) == 1
            assert any((end_name in refs[0]['text'] for end_name in ('薄明END', '黄昏END', '闇END')))
        selected_refs = flag_references[selected]
        assert selected_refs
        events.append({'chapter': chapter, 'event': event, 'storyflow_row': rowno, 'original_condition': expected, 'ending_flags': endings, 'route_or_selection_flag': selected, 'ending_flag_writes': [flag_references[flag][0] for flag in endings], 'selection_flag_writes': selected_refs})
image, segments = native.nso_image(WORK / 'update.nso')
metadata = native.Metadata(WORK / 'update/Data/Managed/Metadata/global-metadata.dat')
methods = {int(address, 16): labels for address, labels in json.loads((WORK / 'native_methods.json').read_text(encoding='utf-8')).items()}
addresses = sorted(methods)
disassembler = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
disassembler.detail = True
dump = []
literal_indices = set()
method_instructions = {}
targets = {30748848: 'App.SettingManager.GetOccuredScenario', 31098624: 'SceneClass.ChartSceneClass.CheckUnlocked', 32454048: 'App.ScriptRunner.get_CurrentScriptName', 30641840: 'App.SystemSaveData.get_ScriptReadAll', 30721984: 'App.SystemManager.SetScriptRead'}

def literal_at_global(address):
    """The global slot points to an IL2CPP usage slot, containing a tagged index."""
    if not 0 <= address <= len(image) - 8:
        return None
    pointer, = struct.unpack_from('<Q', image, address)
    if not 0 <= pointer <= len(image) - 8:
        return None
    token, = struct.unpack_from('<Q', image, pointer)
    if token >> 29 != 5 or not token & 1:
        return None
    index = (token & 536870911) >> 1
    if index >= len(metadata.literals):
        return None
    return (index, metadata.literals[index])
for start, label in targets.items():
    end = addresses[bisect_right(addresses, start)]
    dump.append(f'\n## {label} at {start:#x}\n')
    pages = {}
    instructions = list(disassembler.disasm(bytes(image[start:end]), start))
    method_instructions[start] = instructions
    for inst in instructions:
        info = ''
        operands = inst.operands
        if inst.mnemonic in ('b', 'bl') and operands[0].type == capstone.arm64.ARM64_OP_IMM:
            info = ' ; ' + ' | '.join(methods.get(operands[0].imm, []))
        if inst.mnemonic == 'adrp':
            pages[operands[0].reg] = operands[1].imm
        elif inst.mnemonic == 'ldr' and len(operands) == 2 and (operands[1].type == capstone.arm64.ARM64_OP_MEM):
            memory = operands[1].mem
            if memory.base in pages and memory.index == 0:
                resolved = literal_at_global(pages[memory.base] + memory.disp)
                if resolved is not None:
                    index, value = resolved
                    literal_indices.add(index)
                    info = f' ; literal[{index}] = {value!r}'
            pages.pop(operands[0].reg, None)
        dump.append(f'{inst.address:08x} {inst.mnemonic:10} {inst.op_str:35}{info}\n')
flow_instructions = {inst.address: inst for inst in method_instructions[30748848]}
assert flow_instructions[30750856].op_str == 'w8, #0x3e9'
assert flow_instructions[30750908].operands[0].imm == 30557072
assert flow_instructions[30750996].operands[0].imm == 30557040
chart_instructions = {inst.address: inst for inst in method_instructions[31098624]}
assert chart_instructions[31100276].operands[0].imm == 30543840
assert chart_instructions[31100288].op_str == 'x1, [x0, #0x108]'
assert chart_instructions[31100324].operands[0].imm == 30557040
assert chart_instructions[31100336].op_str == 'x9, x1, [x8, #0x1c8]'
assert chart_instructions[31100444].operands[0].imm == 61659104
with zipfile.ZipFile(PATCH) as archive:
    assert sha(PATCH.read_bytes()) == RECEIPT['zip_sha256']
    assert archive.read(PREFIX + FLOW) == originals['update']
    patched_metadata_bytes = archive.read(PREFIX + 'Data/Managed/Metadata/global-metadata.dat')
    metadata_path = BUILD / 'payload/romfs/Data/Managed/Metadata/global-metadata.dat'
    assert patched_metadata_bytes == metadata_path.read_bytes()
    patched_metadata = native.Metadata(metadata_path)
    used_literals_changed = [{'index': index, 'source': metadata.literals[index], 'patch': patched_metadata.literals[index]} for index in sorted(literal_indices) if metadata.literals[index] != patched_metadata.literals[index]]
    controls = {'IF(', '&&', '||', ')', 'BAD', '-BAD'}
    for index in literal_indices:
        value = metadata.literals[index]
        if value in controls or re.fullmatch('EV\\d{3}-\\d{3}', value):
            assert value == patched_metadata.literals[index], (index, value, patched_metadata.literals[index])
    assert not any(('/exefs/' in name.lower() for name in archive.namelist()))
    for event in events:
        for reference in event['selection_flag_writes']:
            patched_script = archive.read(PREFIX + 'Data/StreamingAssets/Script/' + reference['script']).decode('utf-8-sig')
            assert re.search('^\\s*FLAG_ON\\s*\\(\\s*' + event['route_or_selection_flag'] + '\\s*\\)', patched_script, re.M)
    source_environment = UnityPy.load(str(WORK / 'update/Data/sharedassets16.assets'))
    patch_environment = UnityPy.load(archive.read(PREFIX + 'Data/sharedassets16.assets'))

    def tables(environment):
        return {obj.read().m_Name: obj.read().m_Script for obj in environment.objects if obj.type.name == 'TextAsset'}
    source_tables = tables(source_environment)
    patch_tables = tables(patch_environment)
    assert csv_rows(source_tables['ChartDataBase'].encode('utf-8')) == csv_rows(patch_tables['ChartDataBase'].encode('utf-8'))
    for name in source_tables:
        if name.startswith('BranchDataBase'):
            assert source_tables[name] == patch_tables[name]
    chart_rows = list(csv.reader(io.StringIO(source_tables['ChartDataBase'], newline='')))
    for event in events:
        chart_matches = [row for row in chart_rows if len(row) > 3 and row[3] == event['event']]
        assert len(chart_matches) == 1
        event['chart_row'] = chart_matches[0]
evidence = {'source_identity': identity, 'base_and_update_storyflow_equal': True, 'patch': str(PATCH), 'patch_sha256': RECEIPT['zip_sha256'], 'all_15_patch_conditions_equal_original': True, 'chart_and_branch_tables_equal_original': True, 'original_code_no_exefs_override': True, 'metadata_debug_prose_differences': used_literals_changed, 'events': events, 'static_verified': True, 'game_runtime_tested': False, 'interpretation': {'eligibility': "Each original interlude requires a matching Thin Dawn/Twilight/Darkness ending flag AND that chapter's route/selection flag.", 'bad_endings': 'BAD endings are excluded from all fifteen eligibility conditions.', 'chart': 'Normal Chart CheckUnlocked uses current event name or the system ScriptReadAll list; choosing a preceding option alone does not mark an unseen interlude read.'}}
json_path = WORK / 'common_interlude_gates_evidence_20261212.json'
json_path.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
disasm_path = WORK / 'common_interlude_gates_disasm_20261212.txt'
disasm_path.write_text(''.join(dump), encoding='utf-8')
report_path = Path(_ptp_config.value('input_a881bff19a')) / '[NS-JP]薄桜鬼異聞 ベレジンスキーの魔女_Common前三章15个幕间解锁复核_20261212.md'
lines = ['# Common Chapter 1、2、3 章末十五个角色幕间：原版条件复核\n', '本次只读核验，没有改动译库或补丁，没有新打包。\n', '直接挂载用户提供的本体 v0 和更新 v65536 NSP，二者的 STORYFLOW.csv 完全相同，SHA-256：`' + sha(originals['update']) + '`。\n', '## 结论\n', _ptp_config.value('text_data_f280d8613f'), _ptp_config.value('text_data_8873b98f10'), '## 原版条件\n', '| 章节 | 幕间 | STORYFLOW.csv 行 | 条件 |\n|---|---|---:|---|']
table_rows = []
for event in events:
    table_rows.append(f"| Chapter {event['chapter']} | {event['event']} | {event['storyflow_row']} | {event['original_condition'].replace('|', '&#124;')} |")
lines.append('\n'.join(table_rows) + '\n')
lines += ['\n## 当前补丁\n', _ptp_config.value('text_data_2efdb4de60'), f"补丁 SHA-256：`{RECEIPT['zip_sha256']}`。\n", '复核凭证：`' + str(json_path) + '`；带字面量注释的原版消费者反汇编：`' + str(disasm_path) + '`。\n', _ptp_config.value('text_data_1518f41696')]
report_path.write_text('\n'.join(lines).replace('|---|---|---:|---|\n\n|', '|---|---|---:|---|\n|'), encoding='utf-8')
print(json.dumps({'events_verified': len(events), 'source': identity, 'original_conditions_retained': True, 'metadata_prose_differences': used_literals_changed, 'report': str(report_path), 'game_runtime_tested': False}, ensure_ascii=False, indent=2))
