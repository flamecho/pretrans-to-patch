"""Translate Yamiiro native prompts and build an Atmosphere NSO IPS patch."""
import _ptp_source_config_e4007157ff as _ptp_config
import hashlib
import json
from pathlib import Path
import re
import struct
from inventory_yamiiro_native_ui import inventory
TITLE = '010024F024250000'
OFFSET_BIAS = 256
CONTROL = re.compile('\\$A\\d+|\\$A\\(\\d+\\)|\\$[bnN]|\\$d|\\$K(?:\\d+|\\(\\d+\\))|\\$C\\[[^\\]]+\\]|\\$C\\([^)]*\\)')
FORMAT = re.compile('%(?:\\d+\\$)?[-+#0 ]*\\d*(?:\\.\\d+)?[dsf]')
TRANSLATIONS = _ptp_config.value('translations_05d1ded382')

def sha(data):
    return hashlib.sha256(data).hexdigest()

def make_ips(records):
    output = bytearray(b'PATCH')
    for offset, payload in sorted(records.items()):
        address = offset + OFFSET_BIAS
        assert 0 <= address < 16777216 and 0 < len(payload) <= 65535
        output.extend(address.to_bytes(3, 'big'))
        output.extend(len(payload).to_bytes(2, 'big'))
        output.extend(payload)
    output.extend(b'EOF')
    return bytes(output)

def apply_ips(native, patch):
    assert patch.startswith(b'PATCH') and patch.endswith(b'EOF')
    output = bytearray(native)
    position = 5
    previous_end = 0
    while position < len(patch) - 3:
        address = int.from_bytes(patch[position:position + 3], 'big') - OFFSET_BIAS
        size = int.from_bytes(patch[position + 3:position + 5], 'big')
        position += 5
        assert address >= previous_end and size and (address + size <= len(output))
        output[address:address + size] = patch[position:position + size]
        position += size
        previous_end = address + size
    assert position == len(patch) - 3
    return bytes(output)

def build(work):
    rows = inventory(work)
    (work / 'native_ui_inventory.json').write_text(json.dumps({'native_japanese_c_strings': len(rows), 'directly_referenced_strings': sum((bool(row['direct_refs']) for row in rows)), 'strings': rows}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    by_source = {}
    for row in rows:
        by_source.setdefault(row['source'], []).append(row)
    missing = sorted(set(TRANSLATIONS) - set(by_source))
    assert not missing, missing
    nso = (work / 'main').read_bytes()
    native = (work / 'main.flat').read_bytes()
    build_id = nso[64:96].hex().upper()
    assert len(build_id) == 64 and any(build_id)
    patches = {}
    sources = []
    glyphs = set((work / 'script_ready/required_glyphs.txt').read_text('utf-8'))
    for source, target in TRANSLATIONS.items():
        source_bytes = source.encode('utf-8')
        target_bytes = target.encode('utf-8')
        assert len(target_bytes) <= len(source_bytes), (source, target, len(source_bytes), len(target_bytes))
        assert CONTROL.findall(source) == CONTROL.findall(target), (source, target, 'control codes')
        assert FORMAT.findall(source) == FORMAT.findall(target), (source, target, 'format fields')
        assert source.count('\n') == target.count('\n'), (source, target, 'newlines')
        matches = by_source[source]
        if source == 'ガリカ':
            assert len(matches) == 1 and matches[0]['direct_refs'] == [2747948]
            assert len(source_bytes) == len(target_bytes) == 9
        payload = target_bytes + b'\x00' * (len(source_bytes) - len(target_bytes) + 1)
        for row in matches:
            assert native[row['offset']:row['end'] + 1] == source_bytes + b'\x00'
            assert row['offset'] not in patches
            patches[row['offset']] = payload
            sources.append({'offset': row['offset'], 'source': source, 'translation': target, 'origin': '本作原生系统UI字符串补译'})
        glyphs.update((char for char in target if ord(char) >= 32))
    default_name_source = 'リカ'
    default_name_target = '莉卡'
    default_name_source_bytes = default_name_source.encode('utf-16le') + b'\x00\x00'
    default_name_target_bytes = default_name_target.encode('utf-16le') + b'\x00\x00'
    default_name_offsets = []
    position = 0
    while True:
        position = native.find(default_name_source_bytes, position)
        if position < 0:
            break
        default_name_offsets.append(position)
        position += len(default_name_source_bytes)
    assert len(default_name_offsets) == 1, default_name_offsets
    default_name_offset = default_name_offsets[0]
    patches[default_name_offset] = default_name_target_bytes
    glyphs.update(default_name_target)
    glyphs.discard('\u200b')
    (work / 'script_ready/required_glyphs.txt').write_text(''.join(sorted(glyphs)), encoding='utf-8')
    ips = make_ips(patches)
    patched = apply_ips(native, ips)
    assert patched[default_name_offset:default_name_offset + len(default_name_target_bytes)] == default_name_target_bytes
    for record in sources:
        source_bytes = record['source'].encode('utf-8')
        target_bytes = record['translation'].encode('utf-8')
        start = record['offset']
        assert patched[start:start + len(source_bytes) + 1] == target_bytes + b'\x00' * (len(source_bytes) - len(target_bytes) + 1)
    out = work / 'script_ready/native_ui'
    out.mkdir(exist_ok=True)
    (out / f'{build_id}.ips').write_bytes(ips)
    (work / 'script_ready/native_ui_sources.json').write_text(json.dumps(sources, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    default_name_provenance = {'source': default_name_source, 'translation': default_name_target, 'encoding': 'UTF-16LE', 'offset': default_name_offset, 'origin': '用户确认新游戏默认名为「リカ」；同作 SQLite 人工译文中该简称对应“莉卡”；按等长UTF-16LE替换。'}
    metadata_sources_path = work / 'script_ready/metadata_sources.json'
    metadata_sources = json.loads(metadata_sources_path.read_text('utf-8'))
    metadata_sources['default_name'] = default_name_provenance
    metadata_sources_path.write_text(json.dumps(metadata_sources, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    proof = {'build_id': build_id, 'title_id': TITLE, 'source_main_sha256': sha(nso), 'source_flat_sha256': sha(native), 'native_japanese_c_strings': len(rows), 'directly_referenced_strings': sum((bool(row['direct_refs']) for row in rows)), 'translated_native_strings': len(sources), 'unique_native_strings': len(TRANSLATIONS), 'default_name': default_name_provenance, 'ips_sha256': sha(ips), 'ips_bytes': len(ips), 'patched_offsets': sorted(patches), 'required_glyphs': len(glyphs), 'runtime_tested': False}
    (work / 'script_ready/native_ui_proof.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Native UI patch built', proof, flush=True)
    return proof
if __name__ == '__main__':
    build(Path(__file__).resolve().parents[1] / _ptp_config.value('input_a6c872603c'))
