# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Read the confirmed Unity 6000.5.1f1 Crown Utage serialization."""
import json, hashlib
from pathlib import Path

def unpack(data_dir, out_dir):
    import UnityPy
    from UnityPy.helpers.TypeTreeNode import TypeTreeNode
    data = Path(data_dir)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    nodes = json.loads(Path(__file__).with_name('utage_crown_nodes.json').read_text(encoding='utf-8'))
    path = data / 'sharedassets0.assets'
    env = UnityPy.load(str(path))
    version = next(iter(env.assets)).unity_version
    assert version == '6000.5.1f1', ('Unconfirmed Unity version', version)
    seen = []
    for obj in env.objects:
        key = str(obj.path_id)
        if key not in nodes:
            continue
        assert obj.type.name == 'MonoBehaviour'
        result = obj.read_typetree(nodes=TypeTreeNode.from_list(nodes[key]), check_read=True)
        expected = {'795': 'Boot.chapter', '796': 'Crown.book', '797': 'Crown.scenarios'}[key]
        assert result['m_Name'] == expected
        with (out / f'object_{key}.json').open('w', encoding='utf-8', newline='\n') as f:
            json.dump(result, f, ensure_ascii=False)
        seen.append(key)
    assert set(seen) == set(nodes)
    meta = {'source': str(path.resolve()), 'unity_version': version, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'objects': seen}
    (out / 'source_meta.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return meta
