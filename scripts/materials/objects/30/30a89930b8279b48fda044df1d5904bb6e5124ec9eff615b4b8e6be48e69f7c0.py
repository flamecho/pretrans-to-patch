import _ptp_source_config_c2377310ae as _ptp_config
import hashlib
import json
import sqlite3
import struct
import xml.etree.ElementTree as ET
from project import *
TROPHY_NAMES = _ptp_config.value('trophy_names_c8014daa6e')
CHARACTERS = ['悠斗', '虎太郎', '步梦', '伊织', '露西', '拓海', '伊耶须', '哲', '慎之介']

def main():
    source_path = WORK / 'dec/sce_sys/trophy/NPWR12921_00/TROPHY.TRP'
    source = source_path.read_bytes()
    assert source[:4] == bytes.fromhex('dc a2 4d 00')
    version, declared_length, count, entry_size = struct.unpack_from('>IQII', source, 4)
    assert version == 2 and declared_length == len(source) and (count == 32) and (entry_size == 64)
    members = []
    for index in range(count):
        entry = source[64 + index * 64:128 + index * 64]
        name = entry[:32].split(b'\x00', 1)[0].decode('ascii')
        offset, size, flags = struct.unpack_from('>QQI', entry, 32)
        assert offset % 16 == 0 and offset + size <= len(source)
        members.append({'name': name, 'offset': offset, 'size': size, 'flags': flags, 'entry': entry, 'data': source[offset:offset + size]})
    rebuilt = bytearray(source[:64 + count * 64])
    for member in members:
        rebuilt += b'\x00' * (-len(rebuilt) % 16)
        assert len(rebuilt) == member['offset']
        rebuilt += member['data']
    rebuilt += b'\x00' * (-len(rebuilt) % 16)
    rebuilt[28:48] = b'\x00' * 20
    rebuilt[28:48] = hashlib.sha1(rebuilt).digest()
    assert bytes(rebuilt) == source
    payload = next((m['data'] for m in members if m['name'] == 'TROP.SFM'))
    assert payload.startswith(b'<!--Sce-Np-Trophy-Signature:')
    xml = ET.fromstring(payload)
    targets = {'title-name': 'TOKYO山手BOYS for V MAIN DISC', 'title-detail': '《TOKYO山手BOYS for V MAIN DISC》的奖杯组'}
    with sqlite3.connect(WORK / 'translation.sqlite') as db:
        donors = {s: (i, json.loads(t)['rengong']) for i, s, t in db.execute('SELECT id,source,machineTrans FROM artificialtrans')}
    plan = []

    def add(element, target, selector):
        source_text = element.text or ''
        record = {'member': 'TROP.SFM', 'selector': selector, 'source': source_text, 'target': target, 'provenance': 'direct_model_supplement_no_external_api', 'deployment_status': 'not_packaged_signed_psv_shell_resource'}
        if source_text in donors:
            record['db_id'], record['target'] = donors[source_text]
            record['provenance'] = 'sqlite_exact_reviewed'
        plan.append(record)
        element.text = record['target']
    for name, target in targets.items():
        add(xml.find(name), target, f'/{xml.tag}/{name}')
    trophies = xml.findall('trophy')
    assert len(trophies) == 29
    for trophy in trophies:
        identifier = trophy.attrib['id']
        number = int(identifier)
        if identifier in TROPHY_NAMES:
            name, detail = TROPHY_NAMES[identifier]
        elif 2 <= number <= 10:
            character = CHARACTERS[number - 2]
            name, detail = (character + '结局', f'告白大会结束后，与{character}获得幸福')
        elif 11 <= number <= 19:
            character = CHARACTERS[number - 11]
            name, detail = (character + '真结局', f'与{character}一同见证了真正的童话')
        else:
            raise AssertionError(identifier)
        add(trophy.find('name'), name, f"/trophyconf/trophy[@id='{identifier}']/name")
        add(trophy.find('detail'), detail, f"/trophyconf/trophy[@id='{identifier}']/detail")
    save(WORK / 'managedui_trophy_translation_plan.json', plan)
    target_path = WORK / 'managedui_trophy/TROP_zh_reference_only.xml'
    ET.ElementTree(xml).write(target_path, encoding='utf-8', xml_declaration=True)
    evidence = {'source_sha256': sha(source_path), 'source_size': len(source), 'entries': len(members), 'original_sha1_verified': True, 'original_rebuild_byte_identical': True, 'signed_members': ['TROP.SFM', 'TROPCONF.SFM'], 'text_fields': len(plan), 'trophy_ids_types_and_unlock_flags_unchanged': True, 'runtime_payload_created': False, 'reason': 'Sony NP trophy XML contains native signature. No signing or signature-bypass behavior proven for the requested native Vita patch. Keep accepted source unchanged; translated ledger is reference only.', 'runtime_tested': False}
    save(WORK / 'managedui_trophy_audit.json', evidence)
    save(DURABLE / '奖杯资源静态核验.json', evidence)
    log(f'PSV奖杯资源已静态核验：32成员、29奖杯、{len(plan)}个文字字段，原容器逐字节重建一致。奖杯XML含Sony签名，尚无已证实的原生签名重建路径；中文台账另存参考，不把失效签名资源放入补丁。')
    print(json.dumps(evidence, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
