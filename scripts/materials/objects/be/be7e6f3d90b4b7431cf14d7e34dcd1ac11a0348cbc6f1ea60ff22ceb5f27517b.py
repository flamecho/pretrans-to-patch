import _ptp_source_config_50b437fb59 as _ptp_config
from collections import Counter, defaultdict
from pathlib import Path
from io import BytesIO
import json
import sys
import zipfile
WORK = Path(__file__).resolve().parent
BASE = Path(_ptp_config.value('input_c7d5a8b1cf'))
ASSETS = 'atmosphere/contents/010090802801A000/romfs/Data/StreamingAssets/aa/Switch/'
sys.path.insert(0, str(WORK / 'deps'))
import UnityPy

def read_script(raw):
    env = UnityPy.load(BytesIO(raw))
    obj, = [o for o in env.objects if o.type.name == 'MonoBehaviour']
    return (env, obj, obj.read_typetree())

def select_commands(tree):
    return {r['rid']: r for r in tree['references']['RefIds'] if r['type']['class'].startswith('CSelect')}

def main():
    counts = Counter()
    samples = defaultdict(list)
    fields = Counter()
    report = []
    with zipfile.ZipFile(BASE) as base:
        for path in sorted((WORK / 'original/scripts').glob('*.bundle')):
            _, _, tree = read_script(path.read_bytes())
            member = ASSETS + path.name
            baseline = read_script(base.read(member))[2] if member in base.namelist() else tree
            orig = select_commands(tree)
            mod = select_commands(baseline)
            assert orig.keys() == mod.keys()
            for rid, command in orig.items():
                kind = command['type']['class']
                counts[kind] += 1
                row = {'script': tree['m_Name'], 'bundle': path.name, 'kind': kind, 'rid': rid, 'before': command['data'], 'shipped': mod[rid]['data']}
                report.append(row)
                if len(samples[kind]) < 3:
                    samples[kind].append(row)
                if command['data'] != mod[rid]['data']:
                    fields[kind, tuple((key for key in command['data'] if command['data'][key] != mod[rid]['data'][key]))] += 1
    (WORK / 'choices.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(counts, fields, sep='\n')
    for label, rows in samples.items():
        print(label)
        for row in rows:
            print(json.dumps(row, ensure_ascii=False))
if __name__ == '__main__':
    main()
