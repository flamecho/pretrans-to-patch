"""Translate bounded text fields, retaining all binary condition/ID fields."""
import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_786b8890dc'))
from revision_common import *
import ctypes, struct, sqlite3, zipfile, unicodedata
QT = _ptp_config.value('text_data_59036ec91a')
LABELS = _ptp_config.value('labels_65fe58b4d7')

def simplify(text):
    fn = ctypes.windll.kernel32.LCMapStringEx
    fn.argtypes = [ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_int, ctypes.c_wchar_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ssize_t]
    if not text:
        return text
    count = fn('zh-CN', 33554432, text, len(text), None, 0, None, None, 0)
    assert count > 0
    out = ctypes.create_unicode_buffer(count + 1)
    assert fn('zh-CN', 33554432, text, len(text), out, count, None, None, 0) == count
    return out[:count]

def item_parse(data):
    pos = 4
    result = []
    for i in range(struct.unpack_from('<I', data)[0]):
        header = data[pos:pos + 12]
        pos += 12
        strings = []
        for j in range(2):
            n, pad = struct.unpack_from('<II', data, pos)
            pos += 8
            assert pad == -n % 4
            s = data[pos:pos + n].decode('utf8')
            pos += n
            assert data[pos:pos + pad] == b'\x00' * pad
            pos += pad
            strings.append(s)
        result.append({'header': header.hex(), 'strings': strings})
    assert pos == len(data)
    return result

def item_build(records):
    out = bytearray(struct.pack('<I', len(records)))
    for r in records:
        out += bytes.fromhex(r['header'])
        for s in r['strings']:
            data = s.encode('utf8')
            pad = -len(data) % 4
            out += struct.pack('<II', len(data), pad) + data + b'\x00' * pad
    return bytes(out)

def main():
    import copy
    original = (WORK / 'original_ITEM_LIST.BIN').read_bytes()
    records = item_parse(original)
    assert item_build(records) == original
    changed = copy.deepcopy(records)
    ledger = []
    required = ''
    for i, r in enumerate(changed):
        for j, s in enumerate(r['strings']):
            zh = simplify(s)
            r['strings'][j] = zh
            required += zh
            if zh != s:
                ledger.append({'asset': 'ITEM_LIST.BIN', 'record': i, 'field': j, 'source': s, 'chinese': zh, 'provenance': 'local_traditional_to_simplified_mapping'})
    encoded = item_build(changed)
    assert len(encoded) == len(original)
    assert item_parse(encoded) == changed
    (WORK / 'core_text_assets/ITEM_LIST.BIN').write_bytes(encoded)
    targets = [s.split('|', 1) for s in QT.splitlines()]
    assert len(targets) == 84
    original = (WORK / 'original_QT_LIST.BIN').read_bytes()
    patched = bytearray(original)
    restore = bytearray(original)
    assert len(original) == 4 + 84 * 324
    intake = json.loads((REPORT / 'source-baseline-intake.json').read_text('utf8'))
    donor = {}

    def norm(s):
        return ''.join((c for c in unicodedata.normalize('NFKC', s) if not c.isspace()))
    with zipfile.ZipFile(intake['donor']['path']) as z:
        db = sqlite3.connect(':memory:')
        db.deserialize(z.read(next((n for n in z.namelist() if n.endswith('.sqlite'))), pwd=__import__('os').environ.get('PRETRANS_ARCHIVE_PASSWORD', '').encode('utf-8') or None))
        for jp, zh in db.execute("select source,json_extract(machineTrans,'$.rengong') from artificialtrans"):
            if isinstance(zh, str) and zh:
                donor.setdefault(norm(jp), set()).add(zh)
    for i in range(84):
        for off, size in ((56, 32), (88, 32), (120, 128), (248, 32), (280, 32)):
            start = 4 + 324 * i + off
            old = original[start:start + size]
            jp = old.split(b'\x00')[0].decode('cp932')
            assert old[len(jp.encode('cp932')):] == b'\x00' * (size - len(jp.encode('cp932')))
            zh = targets[i][0 if off == 56 else 1] if off in (56, 120) else LABELS[jp]
            candidates = donor.get(norm(jp), set())
            provenance = 'current_model_auxiliary_translation'
            if len(candidates) == 1 and norm(next(iter(candidates))) == norm(zh):
                zh = next(iter(candidates))
                provenance = 'sqlite_contextually_confirmed_equal'
            assert zh.count('\\') == jp.count('\\'), (i, off, jp, zh)
            raw = zh.encode('utf8')
            assert len(raw) < size, (i, off, zh, len(raw), size)
            patched[start:start + size] = raw + b'\x00' * (size - len(raw))
            required += zh
            ledger.append({'asset': 'QT_LIST.BIN', 'record': i, 'field_offset': off, 'capacity': size, 'source': jp, 'chinese': zh, 'source_encoding': 'cp932', 'output_encoding': 'utf8', 'provenance': provenance, 'database_candidates': sorted(candidates)})
    for i in range(84):
        for off, size in ((56, 32), (88, 32), (120, 128), (248, 32), (280, 32)):
            start = 4 + 324 * i + off
            restore[start:start + size] = patched[start:start + size]
    assert restore == patched
    (WORK / 'core_text_assets/QT_LIST.BIN').write_bytes(patched)
    (WORK / 'core_aux_required_characters.txt').write_text(''.join(sorted(set(required) - set('\x00\\\r\n'))) + '\n', encoding='utf8')
    save(REPORT / 'auxiliary-core-text-ledger.json', {'items': len(records), 'quests': 84, 'quest_text_fields': 420, 'edits': ledger, 'native_readers': {'ITEM_LIST.BIN': ['0x2d34c', '0x10688'], 'QT_LIST.BIN': ['0x112f8', '0x1121c'], 'font_utf8_and_legacy_detection': '0xd9a2c', 'quest_record_bytes': 324}, 'scope_note': '游戏CORE继承了其他作品的人物/任务资料；仅按已解析文字字段简体化与补译，未把这些条目误认作数乱新增剧情。可达性未作完整证明，控制/任务字段原样保留。', 'native_string_consumer_note': '原生字形查找0xd9a2c按前三字节模式识别UTF-8，亦有旧编码分支；QT固定字符串槽改用与本作正文一致的UTF-8并保持槽容量/终止符。', 'runtime_tested': False})
    progress(_ptp_config.value('text_data_3b36a45d20'))
    print('ITEM', len(records), 'QT fields', 420, 'edits', len(ledger), flush=True)
if __name__ == '__main__':
    main()
