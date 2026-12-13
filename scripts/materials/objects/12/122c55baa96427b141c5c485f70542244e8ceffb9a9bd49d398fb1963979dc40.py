"""Write native UTF16 TextAssets over the separately approved font resource."""
from collections import Counter
import sys
from project import *
sys.path.insert(0, str(DEPS))
import UnityPy
from title_psarc import Psarc

def native_bytes(text):
    return b'\xff\xfe' + text.encode('utf-16le')

def main():
    base = WORK / 'psarc/Media/resources.assets'
    font_base = WORK / 'complete_font/resources.assets'
    fontenv = UnityPy.load(str(font_base))
    objects = {o.path_id: o for o in fontenv.objects}
    sourceenv = UnityPy.load(str(base))
    original = {o.path_id: o.get_raw_data() for o in sourceenv.objects}
    rows = json.loads((WORK / 'script_build_ledger.json').read_text('utf8'))
    expected = {}
    for row in rows:
        pid = row['path_id']
        obj = objects[pid]
        assert obj.type.name == 'TextAsset'
        tree = obj.read_typetree()
        assert tree['m_Name'] == row['script']
        source_bytes = tree['m_Script'].encode('utf8', errors='surrogateescape')
        assert source_bytes.startswith(b'\xff\xfe'), pid
        text = Path(row['path']).read_text('utf8')
        payload = native_bytes(text)
        tree['m_Script'] = payload.decode('utf8', errors='surrogateescape')
        obj.save_typetree(tree)
        expected[pid] = payload
    target = WORK / 'build/Media/resources.assets'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(next(iter(objects.values())).assets_file.save())
    reopened = UnityPy.load(str(target))
    actual = {o.path_id: o for o in reopened.objects}
    assert set(actual) == set(original)
    changed = {pid for pid in original if original[pid] != actual[pid].get_raw_data()}
    intended = set(expected) | {10, 4384}
    assert changed <= intended and {10, 4384} <= changed
    for pid, payload in expected.items():
        data = actual[pid].read_typetree()['m_Script'].encode('utf8', errors='surrogateescape')
        assert data == payload, pid
        assert data.decode('utf16')[0:] == payload.decode('utf16')
    for pid in (10, 4384):
        assert actual[pid].get_raw_data() == objects[pid].get_raw_data(), pid
    texture = actual[10].read_typetree()
    assert texture['m_StreamData'] == {'offset': 0, 'size': 0, 'path': ''}
    archive = WORK / 'build/archive.psarc'
    proof = Psarc(WORK / 'dec/archive.psarc').rebuild(archive, {'Media/resources.assets': target.read_bytes()})
    report = {'scripts': len(rows), 'changed_script_ids': sorted(changed - {10, 4384}), 'font_object_ids': [10, 4384], 'unchanged_objects': len(original) - len(changed), 'all_written_scripts_reread_exact': True, 'font_bytes_equal_approved_full_atlas': True, 'atlas_streaming_cleared': True, 'resource_sha256': sha(target), 'psarc_sha256': sha(archive), 'psarc_members': proof, 'runtime_tested': False}
    save(DURABLE / '重建资源与PSARC回读.json', report)
    log(f"剧情与字库已写入原生资源并独立回读：{len(rows)}份脚本、字库2对象；其余{report['unchanged_objects']}对象逐字节未改。PSARC六成员重开通过，5个非目标成员原压缩块完整保留。")
if __name__ == '__main__':
    main()
