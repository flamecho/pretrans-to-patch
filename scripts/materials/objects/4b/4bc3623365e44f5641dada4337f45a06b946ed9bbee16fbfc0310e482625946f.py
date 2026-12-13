# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""断罪のマリア Complete Edition (PC): loaded EXEC resource and item text.

The verified alpha-ROM executable has a truncated packed EXEC resource on
disk. Read its complete resource from the matching running game with --pid,
or reuse a previously recovered serialized script with --exec. No injection.
"""

class _PretransRequiredProfile:
    """Lazy caller-owned literal/JSON profile; no file access during import."""

    def __init__(self, variable):
        self.variable = variable
        self.value = None

    def _load(self):
        if self.value is None:
            import os, json, ast
            path = os.environ.get(self.variable)
            if not path:
                raise ValueError('Provide caller-owned profile path in ' + self.variable)
            with open(path, 'r', encoding='utf-8') as handle:
                text = handle.read()
            self.value = json.loads(text) if path.lower().endswith('.json') else ast.literal_eval(text)
        return self.value

    def __getitem__(self, key):
        return self._load()[key]

    def __iter__(self):
        return iter(self._load())

    def __len__(self):
        return len(self._load())

    def __contains__(self, key):
        return key in self._load()

    def get(self, *args):
        return self._load().get(*args)

    def items(self):
        return self._load().items()

    def keys(self):
        return self._load().keys()

    def values(self):
        return self._load().values()
from pathlib import Path
import argparse, collections, csv, ctypes as c, ctypes.wintypes as wt
import hashlib, io, json, mmap, re, sys
import pefile
import mysteria_pc_text as P
import malie_extract as M
EXE_SHA256 = 'f168a92f1e4ddebc848e0b7dfe75d783a1c8e62c8ea0a0101bef09c33055e9a7'
SCRIPT_SHA256 = 'b63e563728610d282bd01297fe5be72ab8c75331f8c327695cdc161cd9d89c7e'
ITEM_SHA256 = 'cda56819a0f94678361ce05e1337117f3971590f5db542cb984886f5caefeb88'

def instructions(code):
    pc = 0
    while pc < len(code):
        op = code[pc]
        assert op <= 51, (pc, op)
        size = {0: 5, 1: 5, 2: 5, 3: 6, 4: 3, 9: 2, 10: 3, 12: 5, 13: 5, 17: 2, 45: 5, 49: 5, 51: 2}.get(op, 1)
        assert pc + size <= len(code)
        arg = None
        if size >= 5:
            arg = int.from_bytes(code[pc + 1:pc + 5], 'little')
        elif size in (2, 3):
            arg = int.from_bytes(code[pc + 1:pc + 3], 'little') if op == 10 else code[pc + 1]
        yield (pc, op, arg, size)
        pc += size
    assert pc == len(code)

def events(p):
    previous = P.instructions
    P.instructions = instructions
    try:
        yield from P.events(p)
    finally:
        P.instructions = previous

def recover(root, pid):
    kernel = c.WinDLL('kernel32', use_last_error=True)
    psapi = c.WinDLL('psapi', use_last_error=True)
    kernel.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
    kernel.OpenProcess.restype = wt.HANDLE
    kernel.CloseHandle.argtypes = [wt.HANDLE]
    kernel.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, c.POINTER(wt.DWORD)]
    kernel.ReadProcessMemory.argtypes = [wt.HANDLE, c.c_void_p, c.c_void_p, c.c_size_t, c.POINTER(c.c_size_t)]
    psapi.EnumProcessModulesEx.argtypes = [wt.HANDLE, c.c_void_p, wt.DWORD, c.POINTER(wt.DWORD), wt.DWORD]
    handle = kernel.OpenProcess(1040, False, pid)
    if not handle:
        raise c.WinError(c.get_last_error())
    try:
        path = c.create_unicode_buffer(32768)
        length = wt.DWORD(len(path))
        if not kernel.QueryFullProcessImageNameW(handle, 0, path, c.byref(length)):
            raise c.WinError(c.get_last_error())
        exe = Path(path.value)
        assert exe.resolve() == (root / 'mariaCE.exe').resolve(), 'PID does not match the selected game root'
        assert hashlib.sha256(exe.read_bytes()).hexdigest() == EXE_SHA256
        pe = pefile.PE(str(exe), fast_load=True)
        pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_RESOURCE']])
        resource = next((e for e in pe.DIRECTORY_ENTRY_RESOURCE.entries if str(e.name) == 'EXEC'))
        resource = next((e for e in resource.directory.entries if str(e.name) == 'EXEC'))
        assert len(resource.directory.entries) == 1
        resource = resource.directory.entries[0].data.struct
        assert resource.Size == 15533943
        modules = (c.c_void_p * 1024)()
        needed = wt.DWORD()
        if not psapi.EnumProcessModulesEx(handle, modules, c.sizeof(modules), c.byref(needed), 3):
            raise c.WinError(c.get_last_error())
        assert modules[0] and needed.value <= c.sizeof(modules)
        address = modules[0] + resource.OffsetToData
        buf = c.create_string_buffer(resource.Size)
        read = c.c_size_t()
        if not kernel.ReadProcessMemory(handle, address, buf, resource.Size, c.byref(read)):
            raise c.WinError(c.get_last_error())
        assert read.value == resource.Size
        raw = buf.raw
        assert hashlib.sha256(raw).hexdigest() == SCRIPT_SHA256, 'Complete verified EXEC resource is not loaded'
        P.parse_exec(raw)
        print('Recovered complete EXEC resource:', len(raw), 'bytes')
        return raw
    finally:
        kernel.CloseHandle(handle)

def decode(text, default, name_field=False):
    parts = [[]]
    counts = collections.Counter()
    i = 0
    while i < len(text):
        char = ord(text[i])
        i += 1
        if char == 7:
            assert i < len(text)
            sub = ord(text[i])
            i += 1
            counts[sub] += 1
            if sub in (1, 8, 12):
                end = text.find('\x00', i)
                if end < 0:
                    assert name_field and sub in (1, 12)
                    end = len(text)
                payload = text[i:end]
                i = end + 1
                if sub == 1:
                    base, separator, ruby = payload.partition('\n')
                    assert separator and base and ruby
                    parts[-1].append(base)
                elif sub == 12:
                    assert payload == '1', repr(payload)
                    parts[-1].append(default)
            elif sub == 6:
                parts.append([])
            else:
                assert sub == 9, (sub, repr(text))
        elif char == 10:
            counts['soft_lf'] += 1
        elif char == 0:
            counts['nul'] += 1
        else:
            assert char >= 32, (char, repr(text))
            parts[-1].append(chr(char))
    return ([''.join(part) for part in parts if ''.join(part).strip()], counts)

def archive_text(root):
    with (root / 'DATA/GAME.DAT').open('rb') as file, mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as mm:
        assert M.detect_key(mm[:16]) == 11
        entries, info = P.archive_entries(mm, 11)
        assert info['entries'] == 2857 and info['files'] == 2822
        by_name = {name: (offset, size) for name, offset, size in entries}
        offset, size = by_name['extra/item.csv']
        raw = M.read_decrypt(mm, 11, offset, size)
        assert hashlib.sha256(raw).hexdigest() == ITEM_SHA256
        items = list(csv.reader(io.StringIO(raw.decode('cp932'))))
        assert len(items) == 48 and all((len(row) == 2 for row in items))
        offset, size = by_name['extra/scene.csv']
        scene_raw = M.read_decrypt(mm, 11, offset, size)
        scenes = list(csv.reader(io.StringIO(scene_raw.decode('cp932'))))
        assert len(scenes) == 146 and all((len(row) == 5 for row in scenes))
    return (items, scenes, info)

def extract(raw, root, output, work):
    assert hashlib.sha256(raw).hexdigest() == SCRIPT_SHA256
    p = P.parse_exec(raw)
    config = (root / 'MALIE.INI').read_bytes().decode('cp932')
    match = re.search('^NAME01=([^\\r\\n]*)', config, re.M)
    assert match
    default = match[1]
    assert default == 'メアリー', 'This extraction was verified with the source NAME01 default'
    items, scenes, archive_info = archive_text(root)
    es = events(p)
    rows = []
    sources = []
    counts = collections.Counter()
    controls = collections.Counter()
    name = None
    visible = True
    clear = True
    scope = None
    group = None
    groups = []
    excluded = []
    seen = []
    max_body = 0
    labels = {label for label, pc in p['labels']}
    assert all((row[1] in labels for row in scenes)), 'Scene table references an absent script label'

    def emit(text, event, kind, **extra):
        assert text.strip() and (not any((ord(char) < 32 for char in text)))
        rows.append(text)
        sources.append({'line': len(rows), 'kind': kind, 'pc': event.get('pc'), 'scope': scope, **extra})

    def named_text(text, speaker):
        if not speaker:
            return text
        stripped = text.strip()
        if stripped.startswith(('（', '(')):
            counts['source_thoughts'] += 1
        elif stripped.startswith('「') and stripped.endswith('」'):
            counts['source_quoted_dialogue'] += 1
        else:
            text = '「' + text + '」'
            counts['supplemented_dialogue_quotes'] += 1
        return speaker + text
    for event in es:
        kind = event['kind']
        if kind == 'label':
            for label in event['labels']:
                if re.fullmatch('malie_s\\d+', label):
                    scope = label
        elif kind == 'tag':
            match = re.fullmatch("<msgframe visibility='(visible|hidden)'>", event['text'])
            if match:
                visible = match[1] == 'visible'
            match = re.fullmatch("<chapter name='([^']+)'>", event['text'])
            if match:
                emit(match[1], event, 'script_chapter')
                counts['script_chapters'] += 1
        elif kind == 'MALIE_NAME':
            assert name is None
            name = event['text']
            counts['name_calls'] += 1
        elif kind == '_ms_clear':
            name = None
            clear = True
            counts['clear_calls'] += 1
        elif kind in ('_ms_page', '_ms_pause', '_ms_out'):
            counts[kind + '_calls'] += 1
        elif kind == 'message':
            assert clear and event['function'] == 'maliescenario', event['index']
            clear = False
            seen.append(event['index'])
            parts, stats = decode(event['text'], default)
            assert len(parts) <= 1 and stats[6] in (1, 2), event['index']
            assert stats[8] == stats[9] and stats[8] in (0, 1)
            controls.update(stats)
            counts['extra_empty_waits'] += stats[6] - 1
            if not parts:
                counts['empty_messages'] += 1
                name = None
                continue
            text = parts[0]
            speaker = None
            if name is not None:
                names, name_stats = decode(name, default, True)
                assert len(names) <= 1
                counts['name_macros'] += name_stats[12]
                counts['name_ruby'] += name_stats[1]
                if visible and names:
                    speaker = names[0]
            category = None
            if re.fullmatch('[ \\u3000]*★アイテムリストに新項目(?:を追加しました|が追加されました)。?\\u3000.+', text):
                category = 'item_unlock_notice'
            elif text == _PretransRequiredProfile('PRETRANS_TEXT_01A30319F669')[0]:
                category = 'extra_unlock_notice'
            elif event['index'] in (16462, 16464):
                assert text == '削除'
                category = 'deleted_placeholder'
            elif event['index'] == 10095:
                assert text == '図書館問題：全問正解'
                category = 'quiz_result_notice'
            if category:
                assert speaker is None
                counts[category] += 1
                excluded.append({'index': event['index'], 'pc': event['pc'], 'text': text, 'category': category})
            else:
                if speaker:
                    counts['named_messages'] += 1
                if not visible:
                    counts['hidden_frame_script_messages'] += 1
                counts['body_name_macros'] += stats[12]
                counts['story_messages'] += 1
                max_body = max(max_body, len(text))
                emit(named_text(text, speaker), event, 'message', index=event['index'], speaker=speaker, visible=visible)
            name = None
        elif kind == 'FrameLayer_SendMessage' and event['function'] == 'maliescenario':
            assert len(event['args']) == 4 and event['args'][2][0] == 'int'
            command = event['args'][2][1]
            if command == 115:
                assert group is None
                group = {'pc': event['pc'], 'scope': scope, 'options': [], 'wait_pc': None}
            elif command == 116:
                assert group is not None and event['text']
                parts, stats = decode(event['text'], default)
                flag = event['args'][1]
                assert len(parts) == 1 and (not stats) and (flag[0] == 'int') and (flag[1] >> 16 == 1)
                emit(parts[0], event, 'choice', group_pc=group['pc'], flag=flag[1])
                group['options'].append({'pc': event['pc'], 'text': parts[0], 'flag': flag[1]})
                counts['choice_fields'] += 1
                if parts[0] == '時間切れ':
                    counts['timeout_choice_fields'] += 1
            elif command == 117:
                assert group is not None
                group['wait_pc'] = event['pc']
            else:
                assert command == 142
        elif kind == 'System_GetResult' and event['function'] == 'maliescenario':
            assert group and group['wait_pc'] is not None
            assert sum((option['text'] == '時間切れ' for option in group['options'])) == 1
            groups.append(group)
            group = None
    assert group is None and clear and (name is None)
    assert seen == list(range(len(p['indices'])))
    assert counts['script_chapters'] == 94 and len(groups) == 90
    assert counts['choice_fields'] == 311 and counts['body_name_macros'] == 38
    assert counts['name_macros'] == 15 and counts['name_ruby'] == 11
    for index, (title, description) in enumerate(items):
        assert title and description
        title = title.replace('\r', '').replace('\n', '')
        description = description.replace('\r', '').replace('\n', '')
        emit('【' + title + '】' + description, {}, 'item_dictionary', csv_row=index + 1)
        counts['dictionary_items'] += 1
    parsed_instructions = list(instructions(p['vm_code']))
    bounds = {pc for pc, op, arg, size in parsed_instructions}
    assert sum((size for pc, op, arg, size in parsed_instructions)) == len(p['vm_code'])
    assert all((arg in bounds for pc, op, arg, size in parsed_instructions if op in (0, 1, 2)))
    assert all((pc in bounds for label, pc in p['labels']))
    assert all((not pc or pc in bounds for fn, fid, result, pc in p['functions']))
    cursor = 0
    for offset, length in p['indices']:
        assert offset >= cursor and (not any(p['strings'][cursor:offset]))
        cursor = offset + length
    assert not any(p['strings'][cursor:])
    assert len(rows) == counts['story_messages'] + counts['choice_fields'] + counts['script_chapters'] + 48
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text('\n'.join(rows) + '\n', encoding='utf-8-sig', newline='\n')
    summary = {'rows': len(rows), 'bytes': output.stat().st_size, 'sha256': hashlib.sha256(output.read_bytes()).hexdigest(), 'source_sha256': SCRIPT_SHA256, 'source_bytes': len(raw), 'default_name': default, 'counts': dict(counts), 'controls': dict(controls), 'choice_groups': len(groups), 'scene_table_rows': len(scenes), 'instructions': len(parsed_instructions), 'source_messages': len(seen), 'sections': {key: len(p[key]) for key in ('variables', 'functions', 'labels', 'vm_data', 'vm_code', 'indices', 'strings')}, 'archive': archive_info, 'max_body_chars': max_body, 'multi_segment_pages': 0, 'unresolved': 0}
    if work:
        work.mkdir(parents=True, exist_ok=True)
        (work / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
        (work / 'sources.jsonl').write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in sources)), encoding='utf-8', newline='\n')
        (work / 'excluded.json').write_text(json.dumps(excluded, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
        (work / 'layout.json').write_text('{"pages":[]}\n', encoding='utf-8', newline='\n')
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('output', type=Path)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--pid', type=int)
    source.add_argument('--exec', dest='script', type=Path)
    parser.add_argument('--work', type=Path)
    args = parser.parse_args()
    assert hashlib.sha256((args.root / 'mariaCE.exe').read_bytes()).hexdigest() == EXE_SHA256
    raw = args.script.read_bytes() if args.script else recover(args.root, args.pid)
    extract(raw, args.root, args.output, args.work)
if __name__ == '__main__':
    main()
