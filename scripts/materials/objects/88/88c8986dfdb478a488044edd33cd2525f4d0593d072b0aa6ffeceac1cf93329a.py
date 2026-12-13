# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""絶対迷宮グリム Director's Cut (PC): complete loaded Malie script to text.

Use --pid for the matching running game, or --exec for a recovered serialized
script. Only NAME01 from the source malie.ini is read for the protagonist macro.
Source support is bound to the verified executable and complete script hashes.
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
import argparse, collections, ctypes as c, ctypes.wintypes as wt
import hashlib, json, re, struct
import mysteria_pc_text as P
EXE_SHA256 = 'da3d8da3dc602ece81d86826a61b41cdcaa86f33b57fe6a48700f0868a3f6d25'
EXEC_SHA256 = 'b96088172d0903ba91a4011d3e559adf49e196a12cfc4ef6a99132af7f175a78'
SYSTEM_MESSAGES = {568: 'item_notice', 759: 'deleted_placeholder', 760: 'deleted_placeholder', 761: 'deleted_placeholder', 944: 'item_notice', 1249: 'deleted_placeholder', 1326: 'item_notice', 1697: 'item_notice', 1698: 'item_notice', 1699: 'item_notice', 1704: 'item_notice', 2127: 'item_notice', 2128: 'item_notice', 2129: 'item_notice', 2130: 'item_notice', 2131: 'item_notice', 2132: 'item_notice', 3502: 'item_notice', 3503: 'item_notice', 4494: 'deleted_placeholder', 4495: 'deleted_placeholder', 4616: 'deleted_placeholder', 5094: 'item_notice', 5629: 'item_notice', 5630: 'item_notice', 6180: 'item_notice', 6181: 'item_notice', 7624: 'item_notice', 7625: 'item_notice', 7626: 'item_notice', 7990: 'item_notice', 8016: 'item_notice', 8017: 'item_notice', 8018: 'item_notice', 8437: 'item_notice', 8438: 'item_notice', 8439: 'item_notice', 9443: 'deleted_placeholder', 9444: 'deleted_placeholder', 9445: 'deleted_placeholder', 9446: 'deleted_placeholder', 9447: 'deleted_placeholder', 9448: 'deleted_placeholder', 9943: 'item_notice', 12758: 'item_notice', 12759: 'item_notice', 12760: 'item_notice', 14231: 'item_notice', 14745: 'item_notice', 18888: 'item_notice', 19143: 'item_notice', 22738: 'item_notice', 22753: 'ending_unlock_notice', 22754: 'ending_unlock_notice', 22756: 'extra_unlock_notice', 23192: 'item_notice', 23194: 'ending_unlock_notice', 23195: 'ending_unlock_notice', 23197: 'extra_unlock_notice', 23592: 'item_notice', 23594: 'ending_unlock_notice', 23595: 'ending_unlock_notice', 23597: 'extra_unlock_notice', 23676: 'deleted_placeholder', 23677: 'deleted_placeholder', 23987: 'item_notice', 24002: 'deleted_placeholder', 24003: 'deleted_placeholder', 24004: 'deleted_placeholder', 24197: 'item_notice', 24471: 'item_notice', 24749: 'item_notice', 25070: 'item_notice', 25621: 'item_notice', 26085: 'item_notice'}
UNUSED_PLACEHOLDERS = ((1522, 1522), (2158, 2160), (2169, 2173), (4392, 4392), (13921, 13922), (19152, 19157), (19162, 19165), (19182, 19189), (19198, 19200), (19229, 19244), (19269, 19294), (19329, 19330), (19339, 19348), (19376, 19379), (19409, 19409), (19428, 19428), (19430, 19437), (19470, 19491), (19552, 19665), (19668, 19670), (19675, 19676), (19679, 19680), (19683, 19684), (19697, 19700), (19705, 19708), (19717, 19719), (19740, 19747), (19756, 19763), (19776, 19787), (19801, 19813), (19848, 19849), (19852, 19857), (19864, 19867), (19895, 19898), (19928, 19928), (19945, 19948), (19951, 19951), (19953, 19956), (19978, 19988), (20000, 20010), (20015, 20069), (20138, 20184), (20187, 20193), (20198, 20201), (20216, 20223), (20236, 20238), (20259, 20274), (20295, 20319), (20367, 20368), (20371, 20382), (20414, 20417), (20447, 20447), (20464, 20471), (20474, 20474), (20497, 20518), (20534, 20656), (22279, 22279), (22551, 22551), (22573, 22575), (22603, 22605))

def serialized_length(raw):
    pos = 0

    def u32():
        nonlocal pos
        if pos + 4 > len(raw):
            raise ValueError('Truncated serialized script')
        result = struct.unpack_from('<I', raw, pos)[0]
        pos += 4
        return result

    def text():
        nonlocal pos
        size = u32() & 2147483647
        if size % 2 or size > 1000000 or pos + size > len(raw):
            raise ValueError('Invalid string size')
        pos += size
    count = u32()
    if not 0 < count < 20000:
        raise ValueError('Invalid variable count')
    for _ in range(count):
        text()
        t = u32()
        while t:
            u32()
            t = u32()
        pos += 16
    u32()
    count = u32()
    if count > 10000:
        raise ValueError('Invalid function count')
    for _ in range(count):
        text()
        pos += 12
    count = u32()
    if count > 100000:
        raise ValueError('Invalid label count')
    for _ in range(count):
        text()
        pos += 4
    size = u32()
    pos += size
    size = u32()
    pos += size
    count = u32()
    pos += count * 8
    size = u32()
    pos += size
    if pos > len(raw):
        raise ValueError('Truncated script blocks')
    return pos

def recover(pid):
    kernel = c.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
    kernel.OpenProcess.restype = wt.HANDLE
    kernel.ReadProcessMemory.argtypes = [wt.HANDLE, c.c_void_p, c.c_void_p, c.c_size_t, c.POINTER(c.c_size_t)]
    kernel.VirtualQueryEx.argtypes = [wt.HANDLE, c.c_void_p, c.c_void_p, c.c_size_t]
    kernel.VirtualQueryEx.restype = c.c_size_t
    kernel.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, c.POINTER(wt.DWORD)]
    kernel.CloseHandle.argtypes = [wt.HANDLE]

    class MBI(c.Structure):
        _fields_ = [('BaseAddress', c.c_void_p), ('AllocationBase', c.c_void_p), ('AllocationProtect', wt.DWORD), ('PartitionId', wt.WORD), ('RegionSize', c.c_size_t), ('State', wt.DWORD), ('Protect', wt.DWORD), ('Type', wt.DWORD)]
    handle = kernel.OpenProcess(1040, False, pid)
    if not handle:
        raise c.WinError(c.get_last_error())
    try:
        path = c.create_unicode_buffer(32768)
        n = wt.DWORD(len(path))
        if not kernel.QueryFullProcessImageNameW(handle, 0, path, c.byref(n)):
            raise c.WinError(c.get_last_error())
        if hashlib.sha256(Path(path.value).read_bytes()).hexdigest() != EXE_SHA256:
            raise ValueError('Selected process is not the verified game executable')
        needle = bytes.fromhex('1200008067005f0069006e0064006500780031000000')
        address = 0
        while address < 4294967296:
            info = MBI()
            if not kernel.VirtualQueryEx(handle, address, c.byref(info), c.sizeof(info)):
                break
            base = info.BaseAddress or 0
            size = info.RegionSize
            address = base + size
            if info.State != 4096 or info.Protect & 257 or (not 10082392 <= size <= 32 * 1024 * 1024):
                continue
            buf = c.create_string_buffer(size)
            n = c.c_size_t()
            if not kernel.ReadProcessMemory(handle, base, buf, size, c.byref(n)):
                continue
            block = buf.raw[:n.value]
            pos = block.find(needle)
            while pos >= 4:
                try:
                    candidate = block[pos - 4:]
                    length = serialized_length(candidate)
                    raw = candidate[:length]
                    if hashlib.sha256(raw).hexdigest() == EXEC_SHA256:
                        P.parse_exec(raw)
                        print('Recovered verified serialized Malie script', hex(base + pos - 4), length)
                        return raw
                except (ValueError, AssertionError, struct.error):
                    pass
                pos = block.find(needle, pos + 1)
        raise ValueError('Complete verified script is not loaded; use a running game with its scenario initialized')
    finally:
        kernel.CloseHandle(handle)

def decode(s, default, name_field=False):
    parts = []
    buf = []
    ct = collections.Counter()
    i = 0
    while i < len(s):
        c = ord(s[i])
        i += 1
        if c == 7:
            sub = ord(s[i])
            i += 1
            ct[sub] += 1
            if sub in (1, 8, 12):
                end = s.find('\x00', i)
                if end < 0:
                    assert name_field and sub == 12
                    end = len(s)
                payload = s[i:end]
                i = end + 1
                if sub == 1:
                    base, sep, ruby = payload.partition('\n')
                    assert sep
                    buf.append(base)
                elif sub == 12:
                    assert payload == '1'
                    buf.append(default)
            elif sub == 6:
                if buf:
                    parts.append(''.join(buf))
                    buf = []
            else:
                assert sub == 9
        elif c in (0, 10):
            continue
        else:
            assert c >= 32
            buf.append(chr(c))
    if buf:
        parts.append(''.join(buf))
    return (parts, ct)

def extract(raw, p, es, default, out, work):
    counts = collections.Counter()
    rows = []
    sources = []
    names = None
    visible = True
    clear = True
    seen = []
    group = None
    groups = []
    excluded = []
    controls = collections.Counter()
    named = []
    scope = None
    notices = _PretransRequiredProfile('PRETRANS_PROFILE_9134F86C0F59')

    def emit(text, e, kind, **extra):
        assert text.strip() and '\n' not in text and (not any((ord(c) < 32 for c in text)))
        rows.append(text)
        sources.append({'line': len(rows), 'kind': kind, 'pc': e['pc'], 'scope': scope, **extra})
    for e in es:
        k = e['kind']
        if k == 'label':
            for label in e['labels']:
                m = re.fullmatch('malie_s(\\d+)', label)
                if m:
                    scope = int(m[1])
        elif k == 'tag':
            m = re.fullmatch("<msgframe visibility='([^']+)'>", e['text'])
            if m:
                assert m[1] in ['visible', 'hidden']
                visible = m[1] == 'visible'
            m = re.fullmatch("<chapter name='([^']+)'>", e['text'])
            if m:
                emit(m[1], e, 'script_chapter')
                counts['script_chapters'] += 1
        elif k == 'MALIE_NAME':
            assert names is None
            names = e['text']
            counts['name_calls'] += 1
        elif k == '_ms_clear':
            names = None
            clear = True
            counts['clear_calls'] += 1
        elif k == '_ms_page':
            counts['page_wait_calls'] += 1
        elif k == 'message':
            assert clear and e['function'] == 'maliescenario', e['index']
            clear = False
            seen.append(e['index'])
            parts, ct = decode(e['text'], default)
            controls.update(ct)
            assert len(parts) <= 1 and ct[6] in (1, 2) and (ct[8] == ct[9]) and (ct[8] in (0, 1)), (e['index'], repr(e['text']))
            counts['extra_empty_waits'] += ct[6] - 1
            if not parts:
                counts['empty_messages'] += 1
                names = None
                continue
            text = parts[0]
            speaker = None
            if names is not None:
                np, nct = decode(names, default, True)
                assert len(np) == 1
                counts['name_macros'] += nct[12]
                if visible:
                    speaker = np[0]
            category = SYSTEM_MESSAGES.get(e['index'])
            if any((a <= e['index'] <= b for a, b in UNUSED_PLACEHOLDERS)):
                category = 'unused_placeholder'
            if category:
                assert any((tag == category and re.fullmatch(pattern, text) for pattern, tag in notices)), (e['index'], text)
            if category:
                assert speaker is None, (e['index'], speaker)
                counts[category] += 1
                excluded.append({'index': e['index'], 'pc': e['pc'], 'text': text, 'category': category})
            else:
                counts['rendered_body_name_macros'] += ct[12]
                if speaker:
                    counts['rendered_speaker_name_macros'] += nct[12]
                    named.append((e['index'], text))
                    if not text.lstrip(' \u3000').startswith('(') and (not any((c in text for c in '「」『』（）'))):
                        text = '「' + text + '」'
                        counts['supplemented_quotes'] += 1
                    else:
                        counts['source_brackets_preserved'] += 1
                    text = speaker + text
                    counts['named_messages'] += 1
                if not visible:
                    counts['hidden_frame_script_messages'] += 1
                counts['voiced_messages' if ct[8] else 'narration_messages'] += 1
                emit(text, e, 'message', index=e['index'], speaker_source=names, visible=visible)
                counts['story_messages'] += 1
            names = None
        elif k == 'FrameLayer_SendMessage' and e['function'] == 'maliescenario':
            assert len(e['args']) == 4 and e['args'][2][0] == 'int'
            command = e['args'][2][1]
            if command == 115:
                assert group is None
                group = {'pc': e['pc'], 'scope': scope, 'options': []}
            elif command == 116:
                assert group is not None and e['text']
                parts, ct = decode(e['text'], default, True)
                assert len(parts) == 1 and (not ct)
                text = parts[0]
                group['options'].append({'pc': e['pc'], 'text': text, 'flags': e['args'][1][1]})
                counts['all_choices'] += 1
                if text == '時間切れ':
                    counts['timeout_choices'] += 1
                else:
                    emit(text, e, 'choice', group_pc=group['pc'])
                    counts['choices'] += 1
            elif command == 117:
                assert group is not None
                group['wait_pc'] = e['pc']
            else:
                assert command == 142
        elif k == 'System_GetResult' and e['function'] == 'maliescenario':
            if group:
                assert 'wait_pc' in group
                groups.append(group)
                group = None
    assert clear and group is None and (seen == list(range(len(p['indices']))))
    padding = []
    cursor = 0
    for off, n in p['indices']:
        assert off >= cursor, (off, cursor)
        padding.append(p['strings'][cursor:off])
        cursor = off + n
    padding.append(p['strings'][cursor:])
    assert not any((any(gap) for gap in padding))
    counts['string_pool_padding_bytes'] = sum(map(len, padding))
    for group in groups:
        assert sum((o['text'] == '時間切れ' for o in group['options'])) == 1
    summary = {'rows': len(rows), 'counts': dict(counts), 'controls': dict(controls), 'groups': len(groups), 'excluded': excluded, 'source_sha256': hashlib.sha256(raw).hexdigest(), 'script_bytes': len(raw), 'message_indices': len(p['indices']), 'strings_bytes': len(p['strings']), 'vm_code_bytes': len(p['vm_code']), 'main_scenarios': sum((bool(re.fullmatch('malie_s\\d+', l)) for l, off in p['labels'])), 'max_body_chars': max((len(t) for idx, t in named)), 'name': default, 'macro_occurrences': counts['rendered_body_name_macros'] + counts['rendered_speaker_name_macros'], 'name_rows': sum((default in t for t in rows))}
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text('\n'.join(rows) + '\n', encoding='utf-8-sig', newline='\n')
    summary.update(bytes=out.stat().st_size, sha256=hashlib.sha256(out.read_bytes()).hexdigest())
    if work:
        work = Path(work)
        work.mkdir(parents=True, exist_ok=True)
        (work / 'sources.jsonl').write_text(''.join((json.dumps(x, ensure_ascii=False) + '\n' for x in sources)), encoding='utf-8', newline='\n')
        (work / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
        (work / 'layout.json').write_text('{"pages":[]}\n', encoding='utf-8', newline='\n')
    print(json.dumps({k: v for k, v in summary.items() if k != 'excluded'}, ensure_ascii=False, indent=2))
    return summary

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('root', type=Path)
    ap.add_argument('output', type=Path)
    source = ap.add_mutually_exclusive_group(required=True)
    source.add_argument('--pid', type=int)
    source.add_argument('--exec', dest='exec_path', type=Path)
    ap.add_argument('--events', type=Path, help='Reuse inspected JSON events for the verified script')
    ap.add_argument('--audit', type=Path)
    args = ap.parse_args()
    exe = args.root / 'grimmDC.exe'
    if hashlib.sha256(exe.read_bytes()).hexdigest() != EXE_SHA256:
        raise ValueError('Unsupported source executable version')
    config = (args.root / 'malie.ini').read_text(encoding='cp932')
    match = re.search('^NAME01=([^\\r\\n]+)$', config, re.M)
    if match is None:
        raise ValueError('Source NAME01 default is missing')
    default = match[1]
    if default != 'ヘンリエッタ':
        raise ValueError('Source NAME01 differs from the verified default')
    raw = args.exec_path.read_bytes() if args.exec_path else recover(args.pid)
    if hashlib.sha256(raw).hexdigest() != EXEC_SHA256:
        raise ValueError('Incomplete or unsupported scenario script')
    p = P.parse_exec(raw)
    bounds = {pc for pc, op, arg, size in P.instructions(p['vm_code'])} | {len(p['vm_code'])}
    assert all((off in bounds for label, off in p['labels']))
    assert all((off in bounds for name, fid, res, off in p['functions']))
    es = json.loads(args.events.read_text(encoding='utf-8')) if args.events else list(P.events(p))
    assert [e['text'] for e in es if e['kind'] == 'message'] == [p['strings'][off:off + size].decode('utf-16-le') for off, size in p['indices']]
    extract(raw, p, es, default, args.output, args.audit)
if __name__ == '__main__':
    main()
