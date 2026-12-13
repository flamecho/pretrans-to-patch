"""Trace source initialization control flow against a saved user-run log."""
import _ptp_source_config_c2377310ae as _ptp_config
from collections import Counter
from pathlib import Path
import hashlib
import json
import re
import struct
import sys
OUT = Path(__file__).resolve().parent
WORK = OUT.parent
sys.path[:0] = [str(WORK), str(WORK / 'diagnostic_deps')]
from project import DURABLE, log
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM

def normalized_instructions(method):
    value = method['instructions'] or []
    return [value] if isinstance(value, dict) else value

def main():
    original = WORK / 'managed_full/Assembly-CSharp.dll.json'
    types = json.loads(original.read_text('utf-8-sig'))
    all_methods = [m for typ in types for m in typ['methods']]
    selected = {'GameMain': {'Update'}, 'mv_UnityVita.mvLteTexInfoManager': {'Init'}, 'GameData.TitleManager': {'SetNowTitleResource', 'InitializeTitleData', 'Initialize', 'ConvertFilePathTexture'}, 'mv_UnityLte.mvUnityLteSaveDataManager': {'InitSaveDataMultiBuf', 'InitVariableSysData'}, 'Scenes.FictionScene': {'Calc'}, 'Scenes.IfDateData': {'SetTitle', 'GetIfDateData'}, 'Scenes.IfDateScene': {'Initialize', 'ScenarioPlay', 'BackScene', '.ctor'}, 'Scenes.ScenarioScene': {'Initialize', 'MakeTextBox'}, 'Scenes.SceneManager': {'Calc', 'InitializeScenes'}}
    chosen = [m for typ in types if typ['type'] in selected for m in typ['methods'] if m['name'] in selected[typ['type']]]
    native_path = WORK / 'diagnostic_native_source_20261205/MonoAssembliesPSP2.elf'
    native = native_path.read_bytes()
    assert hashlib.sha256(native).hexdigest() == '6970953225a9554f1549df0516dd80df437b473b13db67ea0788c7adfbd93715'
    assert struct.unpack_from('<I', native, 28819600)[0] == 2164618832
    methods_base_file, offsets_file = (358192, 8415632)
    rows = []
    disassembler = Cs(CS_ARCH_ARM, CS_MODE_ARM)
    for method in chosen:
        rid = (method['token'] & 16777215) - 1
        start_delta, end_delta = struct.unpack_from('<II', native, offsets_file + rid * 4)
        start, end = (methods_base_file + start_delta, methods_base_file + end_delta)
        assert 0 <= start < end <= 28740936
        va = 2164260864 + start - 224
        rows.append({'signature': method['signature'], 'token': f"0x{method['token']:08x}", 'il': normalized_instructions(method), 'original_file_offset': start, 'original_va': f'0x{va:08x}', 'native_bytes': end - start, 'native_sha256': hashlib.sha256(native[start:end]).hexdigest(), 'native_disassembly': [f'{ins.address:08x} {ins.bytes.hex():10s} {ins.mnemonic} {ins.op_str}' for ins in disassembler.disasm(native[start:end], va)]})
    calls = []
    for method in all_methods:
        for ins in normalized_instructions(method):
            if ins['op'] in ['call', 'callvirt'] and any((key in str(ins['operand']) for key in ['mvLteTexInfoManager::Init()', 'SetNowTitleResource(', 'IfDateData::SetTitle()', 'InitVariableSysData('])):
                calls.append({'caller': method['signature'], 'caller_token': f"0x{method['token']:08x}", 'il_offset': ins['offset'], 'callee': ins['operand']})
    log_path = DURABLE / 'Vita3K启动排查_20261205/原布局DLL_仍无标题_141610.log'
    raw_log = log_path.read_bytes()
    text = raw_log.decode('utf-8', errors='replace')
    texture_reads = []
    for line in text.splitlines():
        if '[open_file]: _sceIoOpen:' in line:
            found = re.search('Texture/(EVE|DC|HM|SM)/lteTexInfo\\.bytes', line)
            if found:
                texture_reads.append({'time': line[1:13], 'title': found.group(1)})
    report = {'scope': 'Static source/native control-flow evidence; no emulator launched or installation changed.', 'managed_source': str(original), 'managed_source_sha256': hashlib.sha256(original.read_bytes()).hexdigest(), 'native_source': str(native_path), 'native_source_sha256': hashlib.sha256(native).hexdigest(), 'log': str(log_path), 'log_sha256': hashlib.sha256(raw_log).hexdigest(), 'actual_open_read_counts': dict(Counter((row['title'] for row in texture_reads))), 'texture_open_sequence': texture_reads, 'movie_open_detected': bool(re.search('Opening file.*Movie/.*\\.mp4', text)), 'source_findings': [{'finding': 'Texture metadata loader itself has no retry loop or memoization.', 'evidence': 'mvLteTexInfoManager.Init 060026dd: ConvertFilePathTexture IL003d; FileStream .ctor IL0047; BinaryFormatter.Deserialize IL0084; Stream.Close IL0094; ret IL0099.'}, {'finding': 'Changing title resources always reloads texture metadata, even if the title value is unchanged.', 'evidence': 'TitleManager.SetNowTitleResource 06001f69 stores m_NowTitleType at IL0002 and calls Init at IL0016 without same-title comparison.'}, {'finding': 'Normal save buffer initialization is a fixed short sequence, not random repeated reads.', 'evidence': 'InitSaveDataMultiBuf 0600269f invokes InitVariableSysData for EVE=1, DC=2, HM=3, SM=4, then saved prior title.'}, {'finding': 'The pre-title IfDate scene selects only DC/HM/SM randomly whenever Initialize runs.', 'evidence': 'IfDateScene.Initialize 06002181 calls SetTitle at IL0000 before its base initialization. IfDateData.SetTitle 06002178 computes rand()%3+2 and invokes SetNowTitleResource at IL001a.'}, {'finding': 'A failed Initialize can leave the scene in the next-frame initialization queue.', 'evidence': 'SceneManager.Calc 06001b2f invokes InitializeScenes at IL0036 each frame. InitializeScenes 06001b2e invokes scene.Initialize at IL001a; collection.Clear at IL0042 is reached only after enumeration completes normally; finally only disposes the enumerator.'}, {'finding': 'A normal ScenarioPlay false result should proceed toward a movie rather than endlessly initialize.', 'evidence': 'IfDateScene.Initialize IL0043 calls ScenarioPlay, false leads BackScene at IL004e. BackScene 0600217f creates MovieScene and ChangeRemoveScene.'}, {'finding': 'Scenario base initialized flag is set only at the end of its first successful initialization.', 'evidence': 'ScenarioScene.Initialize 06001a6d checks m_InitializeFlg IL001d, makes text boxes at IL0086, sets flag true IL011e. Derived IfDateScene.SetTitle runs even if base later returns early.'}], 'interpretation': 'The observed random DC/HM/SM pattern and absent movie are consistent with repeated IfDateScene initialization interrupted by an exception before its init queue is cleared. This is not proof of the exact exception or faulty resource.', 'next_checks': ['Compare the actual translated IfDate script and layout bytes against the source reader, including original line endings, closing syntax and block keys.', 'Inspect MakeTextBox/Initialize before assuming an ordinary false return from ScenarioPlay; a false return has an explicit movie fallback.', 'Do not suppress Init reloads or mark the scene initialized early merely to hide repeated reads.'], 'direct_texture_files_changed_by_this_analysis': False, 'runtime_tested': False, 'installed': False, 'callers': calls, 'methods': rows}
    (OUT / 'texture_init_control_flow.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    (OUT / 'README.md').write_text(_ptp_config.value('text_data_98b1d191f0'), 'utf-8')
    log(_ptp_config.value('text_data_4a7d254e84'))
    print(json.dumps({'report': str(OUT / 'texture_init_control_flow.json'), 'read_counts': report['actual_open_read_counts'], 'methods': len(rows), 'calls': len(calls)}, ensure_ascii=False))
if __name__ == '__main__':
    main()
