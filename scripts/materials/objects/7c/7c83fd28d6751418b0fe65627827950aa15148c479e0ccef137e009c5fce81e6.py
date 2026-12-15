"""Source-locked, offline TYB MAIN/FAN empty-name correction."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_c2377310ae as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import ast
import hashlib
import importlib.util
import json
import struct
import sys
import uuid
import zipfile
import zlib
WORK = Path(__file__).resolve().parent
DOC = Path(_ptp_config.value('input_03f2b03870'))
SKILL = Path(_ptp_config.value('input_e4f93e7726'))
CASE = SKILL / 'project-cases/yamanote-psv-main-fan-20261205'
DUAL = Path(_ptp_config.value('input_1a9f6ac1e2'))
RELEASES = Path(_ptp_config.value('input_9e0435eac4'))
ARCHIVES = Path(_ptp_config.value('input_1c3087948a'))
RUNTIME = ['archive.psarc', 'Media/Managed/Assembly-CSharp.dll', 'Media/Modules/MonoAssembliesPSP2.suprx']
TITLES = {'main': dict(title_id='PCSG01048', version='0.2.5', prior='0.2.4', baseline='TOKYO_YAMANOTE_BOYS_MAIN_PSV_v0.2.4_Alpha8原版8MiB_A阴影_待实机复测_20261207.zip', baseline_sha256='a85e22317047d0de8d7a0f6a86180defec9c5601bccdc054724a0aa611b5073b', source=Path(_ptp_config.value('input_e66048a90c')), original_elf_sha256='6970953225a9554f1549df0516dd80df437b473b13db67ea0788c7adfbd93715', evidence_sha256='d3423e6e9f572641ac2915b16c07e441f1a7e7ae0e17a2c2cc2274dfa59c28fa', original_elf=Path(_ptp_config.value('input_eeed8729b2'))), 'fan': dict(title_id='PCSG01049', version='0.2.2', prior='0.2.1', baseline='TOKYO_YAMANOTE_BOYS_FAN_PSV_v0.2.1_Alpha8原版8MiB_A阴影_待实机复测_20261207.zip', baseline_sha256='95c7e17f86d5d4c3a90059a35342d4e66e83c64dc9a99d8eada9ab6bd95220ce', source=DUAL / 'fan_original/original', original_elf_sha256='1dfa4884f6ec136ad3e4d5d3a57ac9acbbb4e1b00a6bfc99bb07ff8c7524cb3e', evidence_sha256='2c394f6b02dc09f293bdf8c504dccba19bd440e21a74c6dfa8d346e2827147d9', original_elf=WORK / 'fan/original-MonoAssemblies.elf')}
for label, row in TITLES.items():
    row['name'] = f"TOKYO_YAMANOTE_BOYS_{label.upper()}_PSV_v{row['version']}_移除默认名_Alpha8_A_待实机复测_20261208.zip"
sys.path[:0] = [str(SKILL / 'scripts'), str(SKILL / 'dependencies/python/cp313-win_amd64'), str(SKILL / 'dependencies/python/py3-none-any')]
from read_vita_fself import decode_fself
from verify_vita_fself_dump_view import audit as audit_dump_view

def sha(value):
    if isinstance(value, Path):
        with value.open('rb') as stream:
            return hashlib.file_digest(stream, 'sha256').hexdigest()
    return hashlib.sha256(value).hexdigest()

def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', 'utf8')

def log(message):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    line = f'\n- {stamp} TYB MAIN/FAN移除默认名：{message}\n'
    for path in [DOC / '进度.md', Path(_ptp_config.value('input_75030795f8'))]:
        with path.open('a', encoding='utf8') as stream:
            stream.write(line)
    print(message, flush=True)

def u16(data, offset):
    return struct.unpack_from('<H', data, offset)[0]

def u32(data, offset):
    return struct.unpack_from('<I', data, offset)[0]

def compressed(data, position):
    first = data[position]
    if first < 128:
        return (first, position + 1)
    if first < 192:
        return ((first & 63) << 8 | data[position + 1], position + 2)
    assert first < 224
    return ((first & 31) << 24 | int.from_bytes(data[position + 1:position + 4], 'big'), position + 4)

def us_text(data, offset):
    length, at = compressed(data, offset)
    assert length > 0 and length % 2 == 1
    return data[at:at + length - 1].decode('utf-16le')

def imported_functions(path, names, namespace):
    tree = ast.parse(path.read_text('utf8'))
    selected = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    assert {node.name for node in selected} == set(names)
    exec(compile(ast.Module(body=selected, type_ignores=[]), str(path), 'exec'), namespace)
    return namespace
heap = imported_functions(CASE / 'sources/main/diagnostic_aot_v67_20261205/build_original_layout_strings.py', ['metadata_streams'], dict(struct=struct, u16=u16, u32=u32))
metadata_streams = heap['metadata_streams']

class Metadata:
    """Read-only ECMA-335 prefix tables, enough to prove the exact original sites."""

    def __init__(self, data):
        self.data = data
        self.streams = metadata_streams(data)
        table = self.streams['#~']['offset']
        heaps = data[table + 6]
        self.string_size = 4 if heaps & 1 else 2
        self.guid_size = 4 if heaps & 2 else 2
        self.blob_size = 4 if heaps & 4 else 2
        valid = struct.unpack_from('<Q', data, table + 8)[0]
        self.rows = {}
        at = table + 24
        for number in range(64):
            if valid & 1 << number:
                self.rows[number] = u32(data, at)
                at += 4
        index = lambda n: 4 if self.rows.get(n, 0) >= 65536 else 2
        coded = lambda bits, ns: 4 if max((self.rows.get(n, 0) for n in ns)) >= 1 << 16 - bits else 2
        s, g, b = (self.string_size, self.guid_size, self.blob_size)
        self.tdor = coded(2, [2, 1, 27])
        self.member_parent = coded(3, [2, 1, 26, 6, 27])
        self.sizes = {0: 2 + s + g * 3, 1: coded(2, [0, 26, 35, 1]) + s * 2, 2: 4 + s * 2 + self.tdor + index(4) + index(6), 3: index(4), 4: 2 + s + b, 5: index(6), 6: 8 + s + b + index(8), 7: index(8), 8: 4 + s, 9: index(2) + self.tdor, 10: self.member_parent + s + b}
        self.starts = {}
        for number in range(11):
            self.starts[number] = at
            at += self.sizes[number] * self.rows.get(number, 0)
        self.index_size = index
        module = self.starts[0]
        guid_index = self.integer(module + 2 + s, g)
        guid_at = self.streams['#GUID']['offset'] + (guid_index - 1) * 16
        self.mvid = str(uuid.UUID(bytes_le=data[guid_at:guid_at + 16]))

    def integer(self, at, size):
        assert size in (2, 4)
        return int.from_bytes(self.data[at:at + size], 'little')

    def text(self, index):
        at = self.streams['#Strings']['offset'] + index
        end = self.data.index(0, at)
        return self.data[at:end].decode('utf8')

    def row(self, number, rid):
        assert 1 <= rid <= self.rows[number]
        return self.starts[number] + (rid - 1) * self.sizes[number]

    def rva_file(self, rva):
        pe = u32(self.data, 60)
        start = pe + 24 + u16(self.data, pe + 20)
        for n in range(u16(self.data, pe + 6)):
            at = start + n * 40
            size, va, raw_size, raw = struct.unpack_from('<4I', self.data, at + 8)
            if va <= rva < va + max(size, raw_size):
                return raw + rva - va
        raise ValueError('Unmapped method RVA')

    def method(self, token):
        assert token >> 24 == 6
        rid = token & 16777215
        at = self.row(6, rid)
        name = self.text(self.integer(at + 8, self.string_size))
        header = self.rva_file(u32(self.data, at))
        flags = u16(self.data, header)
        if flags & 3 == 2:
            header_size, length = (1, self.data[header] >> 2)
        else:
            assert flags & 3 == 3
            header_size = (flags >> 12) * 4
            assert header_size == 12
            length = u32(self.data, header + 4)
        body = header + header_size
        owners = []
        for tr in range(1, self.rows[2] + 1):
            t = self.row(2, tr)
            mi = t + 4 + self.string_size * 2 + self.tdor + self.index_size(4)
            first = self.integer(mi, self.index_size(6))
            if tr < self.rows[2]:
                following = self.row(2, tr + 1) + 4 + self.string_size * 2 + self.tdor + self.index_size(4)
                last = self.integer(following, self.index_size(6))
            else:
                last = self.rows[6] + 1
            if first <= rid < last:
                type_name = self.text(self.integer(t + 4, self.string_size))
                ns = self.text(self.integer(t + 4 + self.string_size, self.string_size))
                owners.append(ns + '.' + type_name if ns else type_name)
        assert len(owners) == 1
        return dict(token=token, owner=owners[0], name=name, header=header, body=body, size=length, end=body + length)

    def field_name(self, operand):
        assert operand >> 24 == 10
        at = self.row(10, operand & 16777215)
        parent = self.integer(at, self.member_parent)
        name = self.text(self.integer(at + self.member_parent, self.string_size))
        assert parent & 7 == 1
        ref = self.row(1, parent >> 3)
        scope_size = self.sizes[1] - self.string_size * 2
        type_name = self.text(self.integer(ref + scope_size, self.string_size))
        ns = self.text(self.integer(ref + scope_size + self.string_size, self.string_size))
        return ns + '.' + type_name + '::' + name

def require_only_ranges(before, after, ranges):
    assert len(before) == len(after)
    cursor = 0
    changes = 0
    for left, right in sorted(ranges):
        assert cursor <= left < right <= len(before)
        assert before[cursor:left] == after[cursor:left], f'Unexpected difference before {left:#x}'
        changes += sum((a != b for a, b in zip(before[left:right], after[left:right])))
        cursor = right
    assert before[cursor:] == after[cursor:]
    return changes

def check_abs32(elf):
    headers = [struct.unpack_from('<8I', elf, 52 + 32 * n) for n in range(5)]
    ph = headers[2]
    assert ph[0] == 1610612736 and ph[4] % 12 == 0
    count = 0
    for at in range(ph[1], ph[1] + ph[4], 12):
        bits, addend, relative = struct.unpack_from('<III', elf, at)
        if bits & 15 or bits >> 8 & 255 != 2:
            continue
        source, target = (bits >> 16 & 15, bits >> 4 & 15)
        assert source < 2 and target < 2 and (relative + 4 <= headers[source][4])
        literal = headers[source][1] + relative
        value = u32(elf, literal)
        assert value == headers[target][2] + addend & 4294967295
        for delta in [19087360, 54878208]:
            assert value + delta & 4294967295 == headers[target][2] + delta + addend & 4294967295
        count += 1
    return count

def zip_verifier():
    spec = importlib.util.spec_from_file_location('empty_name_zip_verifier', SKILL / 'scripts/verify_patch_zip.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
