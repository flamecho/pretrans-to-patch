import sys
import json
from pathlib import Path

root = Path.cwd()
sys.path.insert(0, str(root / 'deps'))
from livemaker.archive import LMArchive
from livemaker.lsb import LMScript

archive = LMArchive(str(root / 'game.exe'))
result = {}
for name in ['ゲームメイン.lsb', '0000011A.lsb', '00000112.lsb', '00000001.lsb', '00000179.lsb', '0000026E.lsb']:
    script = LMScript.from_lsb(archive.read(name), call_name=name)
    result[name] = [str(cmd) if type(cmd).__name__ != 'TextIns' else 'TextIns' for cmd in script.commands]
    print(name, len(result[name]), flush=True)
    (root / 'routes.json').write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding='utf-8')
