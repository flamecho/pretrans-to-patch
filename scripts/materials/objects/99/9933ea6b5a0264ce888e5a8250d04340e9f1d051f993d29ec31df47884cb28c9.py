raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import re, json, collections
p = Path(_ptp_config.value('input_b4e85dd198'))
s = p.read_text(encoding='utf-8-sig', errors='replace')
marks = list(re.finditer('(?m)^Path = (.*)$', s))
files = []
for i, m in enumerate(marks):
    b = s[m.end():marks[i + 1].start() if i + 1 < len(marks) else len(s)]
    f = re.search('(?m)^Folder = (.*)$', b)
    if not f or f.group(1).strip() != '-':
        continue
    z = re.search('(?m)^Size = (\\d+)$', b)
    files.append((m.group(1), int(z.group(1)) if z else 0))
prefix = 'mac\\badegg.app\\Contents\\Resources\\Data\\StreamingAssets\\package\\'
package = [(x, y) for x, y in files if x.startswith(prefix)]
ext = collections.Counter((Path(x).suffix.lower() or '<none>' for x, _ in package))
rootz = [(x, y) for x, y in files if re.fullmatch('package\\d+\\.zip', x, re.I)]
print('ISO regular files:', len(files))
print('root package archives:', json.dumps(rootz, ensure_ascii=False))
print('StreamingAssets/package files:', len(package), 'bytes:', sum((s for _, s in package)))
print('package extensions:', json.dumps(ext.most_common(20), ensure_ascii=False))
print('largest package members:', json.dumps(sorted(package, key=lambda x: -x[1])[:25], ensure_ascii=False))
print('candidate resource names:', json.dumps([(x, y) for x, y in package if re.search('script|scenario|story|text|dialog|message|novel|adv|chapter|local|language|config|manifest|table|csv|json|xml|txt|dat|index|catalog', x, re.I)][:100], ensure_ascii=False))
print('all root files:', json.dumps([(x, y) for x, y in files if '\\' not in x][:100], ensure_ascii=False))
