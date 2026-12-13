raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from analyze_resources import *
env = framework(WORK / 'original/Data/data.unity3d')
obj = next((o for o in env.objects if o.assets_file.name == 'level2' and o.path_id == 27))
print('embedded', obj.serialized_type.node)
node = obj._get_typetree_node()
print(node.dump_structure())
print('first48', obj.get_raw_data()[:48].hex())
for n in node.traverse():
    if n.m_Name == 'm_Enabled':
        print('before', n.m_MetaFlag)
        n.m_MetaFlag |= 16384
        print('after', n.m_MetaFlag)
print(obj.read_typetree(node))
