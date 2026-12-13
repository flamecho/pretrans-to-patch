raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import collections, json, sys
P = Path(__file__).resolve().parent
sys.path[:0] = [str(P.parent), str(P)]
from source_inventory import ROOT
from probe_ui import strs
import UnityPy
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

def main():
    methods = json.loads((P / 'native_method_map.json').read_text('utf8'))
    byaddr = collections.defaultdict(list)
    for row in methods:
        if row.get('address'):
            byaddr[row['address']].append(row['type'] + '.' + row['name'])
    addresses = sorted(byaddr)
    memory = (P / 'main.mem').read_bytes()
    selected = {'AdvVideoSetting': ['CreateGalleryCategoryList'], 'AdvVideoSettingData': ['get_Category', 'InitFromStringGridRow'], 'MyUguiMovieGallery': ['Open', 'PlayingMovie'], 'MyAdvMovieGalleryData': ['.ctor'], 'MyUguiCategoryListView': ['Init', 'CreateTabButton'], 'MyUguiGalleryCategoryPanel': ['Init', 'OpenCategory'], 'MyUtageSaveLoad': ['OpenCompleteDialogFromCloseConfirm', 'OnClicked']}
    dis = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    results = []
    for method in methods:
        addr = method.get('address', 0)
        if not addr or method['name'] not in selected.get(method['type'], []):
            continue
        end = next((v for v in addresses if v > addr), addr + 1000)
        lines = []
        for ins in dis.disasm(memory[addr:end], addr):
            extra = ''
            if ins.mnemonic in ('bl', 'b') and ins.op_str.startswith('#'):
                dest = int(ins.op_str[1:], 16)
                if dest in byaddr:
                    extra = ' ; ' + ' | '.join(byaddr[dest])
            lines.append(f'{ins.address:x} {ins.mnemonic} {ins.op_str}{extra}')
        results.append(dict(method=method, disassembly=lines))
    (P / 'category_consumers.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf8')
    inventory = []
    for name in ('resources.assets', 'globalgamemanagers.assets', 'level0', 'level1', 'sharedassets1.assets'):
        env = UnityPy.load(str(ROOT / 'romfs_v102/Data' / name))
        for obj in env.objects:
            if obj.type.name != 'MonoBehaviour':
                continue
            header = obj.parse_monobehaviour_head()
            if not header.m_Script:
                continue
            script = header.m_Script.deref_parse_as_object()
            cl = script.m_ClassName
            item = dict(file=name, pid=obj.path_id, cls=cl, namespace=script.m_Namespace, go=header.m_GameObject.deref_parse_as_object().m_Name if header.m_GameObject else '')
            item['strings'] = strs(obj.get_raw_data())
            inventory.append(item)
    (P / 'loaded_component_inventory.json').write_text(json.dumps(inventory, ensure_ascii=False, indent=2), encoding='utf8')
    print('methods', [(r['method']['type'], r['method']['name'], len(r['disassembly'])) for r in results])
    print('classes', dict(collections.Counter((x['cls'] for x in inventory if any((s in x['cls'].lower() for s in ('gallery', 'category', 'saveload', 'manual', 'video', 'localiz', 'languag')))))))
    for r in inventory:
        if any((s in r['cls'].lower() for s in ('gallery', 'category', 'saveload'))):
            print(r)
if __name__ == '__main__':
    main()
