raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_feb6c5f64b as _ptp_config
from pathlib import Path
import sys, zipfile, sqlite3, json, re, collections
w = Path(sys.argv[1])
p = Path(_ptp_config.value('input_dfe2de9db3'))
with zipfile.ZipFile(p) as z:
    print('zip names', z.namelist())
    for name in z.namelist():
        if name.endswith('校验报告.json') or name.endswith('新增补译文本.csv') or name.endswith('安装说明.txt'):
            data = z.read(name)
            (w / Path(name).name).write_bytes(data)
            print('extracted doc', name, len(data))
    if any((n.endswith('校验报告.json') for n in z.namelist())):
        data = json.loads(next((z.read(n) for n in z.namelist() if n.endswith('校验报告.json'))))
        (w / 'embedded_verification.json').write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
        print('verification keys', list(data)[:60])
        print(json.dumps({k: v for k, v in data.items() if k not in {'translations', 'entries', 'records', 'details', 'sources', 'unmatched', 'matches'}}, ensure_ascii=False)[:5000])
pdb = Path(_ptp_config.value('input_38ca42eb08'))
with zipfile.ZipFile(pdb) as z:
    db = sqlite3.connect(':memory:')
    db.deserialize(z.read('Sullyland Nursery Rhyme.sqlite'))
    print('schema', db.execute('select sql from sqlite_master where name="artificialtrans"').fetchone()[0])
    for origin, n in db.execute('select origin,count(*) from artificialtrans group by origin order by count(*) desc limit 20'):
        print('origin', n, repr(origin))
    for pattern in ('MENU', 'OPTION', 'SYSTEM', 'NAME', 'Dictionary', '辞典', 'タイトル', 'はい', 'プロローグをスキップ'):
        rows = db.execute('select id,source,machineTrans,origin from artificialtrans where source like ? limit 5', ('%' + pattern + '%',)).fetchall()
        if rows:
            print('PATTERN', pattern)
            for r in rows:
                print(r)
inst = Path(_ptp_config.value('input_7522887db3'))
print('installed title dir exists', inst.exists())
if inst.exists():
    for d in inst.iterdir():
        print('mod', d.name)
        if d.is_dir():
            for f in d.rglob('*'):
                if f.is_file():
                    print(f.relative_to(d).as_posix(), f.stat().st_size)
