from aru_extract import WORK, OUT, DATA, EVIDENCE, read, json, hashlib, sys, re, collections
import subprocess

tools = type(WORK)(__file__).resolve().parent
sys.path.insert(0,str(tools))
from dual_reading import interleave

rows = [json.loads(entry) for entry in read(EVIDENCE/'events.jsonl').splitlines()]
sources = {name:read(DATA/name).splitlines() for name in {row['source'] for row in rows}}
groups = []
excluded = []
for index,row in enumerate(rows):
    prev = rows[index-1]
    append = False
    if index and prev['boundary']=='l':
        middle = '\n'.join(sources[prev['source']][prev['source_line']-1:row['source_line']]).split('[l]',1)[1]
        reset = re.search(r'\[(?:s_free |free |cm\]|er\]|jump )',middle)
        if reset:
            excluded.append(prev['line'])
        else:
            assert all(prev[key]==row[key] for key in ('source','visible','label')) and row['boundary'] in ('l','p')
            append = True
    if not append: groups.append([])
    groups[-1].append(row['output'])
assert excluded==[743,924,938,1273,1278,4629,4630,8653,9033]
lines, layout = interleave(groups)
merged = {page['merged'] for page in layout['pages']}
segments = {number for page in layout['pages'] for number in page['segments']}
native = [line for number,line in enumerate(lines,1) if number not in merged]
assert native==[row['output'] for row in rows]==read(OUT).splitlines()
assert [line for number,line in enumerate(lines,1) if number not in segments]==[''.join(group) for group in groups]
content = ('\n'.join(lines)+'\n').encode('utf-8-sig')
layout_path = EVIDENCE/'layout.json'
layout_path.write_text(json.dumps(layout,indent=2),encoding='utf8')
candidate = WORK/OUT.name
candidate.write_bytes(content)
def check(path):
    subprocess.run([sys.executable,'-B','-X','utf8',str(tools/'check_text.py'),str(path),'--dual','--expect-dual','--layout-map',str(layout_path)]+(['--allow',str(EVIDENCE/'allow.txt')] if (EVIDENCE/'allow.txt').is_file() else [])+(['--init-charset'] if path==candidate else []),check=True)
check(candidate)
print(len(lines),len(content),len(groups),collections.Counter(map(len,groups)),hashlib.sha256(content).hexdigest(),layout['pages'][:2])
print('Dual reading candidate:', candidate)
