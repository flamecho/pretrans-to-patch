"""Assemble compact, auditable evidence for the startup failure source path."""
import _ptp_source_config_c2377310ae as _ptp_config
from pathlib import Path
import hashlib
import json
import sys
OUT = Path(__file__).resolve().parent
WORK = OUT.parent
sys.path.insert(0, str(WORK))
from project import log

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    managed_file = WORK / 'managed_full/Assembly-CSharp.dll.json'
    types = json.loads(managed_file.read_text('utf-8-sig'))
    lookup = {(t['type'], m['name']): m for t in types for m in t['methods']}
    references = [('Scenario.BlockSearcher', 'Search', [342, 541, 628, 634, 1154]), ('Scenes.IfDateScene', 'Initialize', [0, 67, 72, 78]), ('Scenes.IfDateScene', 'BackScene', [5, 10, 29]), ('Scenes.MovieScene', '.ctor', [12]), ('Scenes.Scene', '.ctor', [53, 59]), ('Scenes.SceneManager', 'Add', [20, 26]), ('Scenes.SceneManager', 'InitializeScenes', [1, 26, 33, 61, 66]), ('Scenes.SceneManager', 'Calc', [54]), ('Scenes.IfDateData', 'SetTitle', [0, 5, 6, 9, 10, 26]), ('IO.StdioFileMediator', 'ReadString', [31, 55, 74, 77])]
    snippets = []
    for typename, name, offsets in references:
        m = lookup[typename, name]
        instructions = m['instructions'] or []
        instructions = [instructions] if isinstance(instructions, dict) else instructions
        snippets.append({'method': m['signature'], 'token': f"0x{m['token']:08x}", 'instructions': [i for i in instructions if i['offset'] in offsets]})
    mscorlib_file = OUT / 'original_mscorlib_list_enumerator.json'
    mscorlib = json.loads(mscorlib_file.read_text('utf-8-sig'))
    cpu_file = OUT / 'native_script_eol_cpu_checks.json'
    cpu = json.loads(cpu_file.read_text('utf-8'))
    report = _ptp_config.value('text_mapping_3e5c8f0572')
    target = OUT / 'startup_failure_causal_chain.json'
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    (OUT / 'README.md').write_text(_ptp_config.value('text_data_019f088ae3'), 'utf-8')
    log(_ptp_config.value('text_data_a77622388c'))
    print(str(target), target.stat().st_size)
if __name__ == '__main__':
    main()
