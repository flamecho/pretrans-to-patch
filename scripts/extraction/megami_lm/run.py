import argparse
import ast
import hashlib
import re
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description='女神の天秤 1.1。Python 3.13 + pylivemaker 1.2.1 + networkx 3.7 + Windows 7-Zip。输出到全新目录。')
parser.add_argument('--self-test', action='store_true', help='仅使用合成样例，不读取游戏')
parser.add_argument('--archive', type=Path, help='本版原始 7z')
parser.add_argument('--output', type=Path, help='尚不存在的输出目录')
args = parser.parse_args()
if args.self_test:
    for filename in ('scan.py','routes.py','novel.py','build.py'):
        tree = ast.parse((root / filename).read_text('utf8'))
        compile(tree, filename, 'exec')
    function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name=='pages')
    scope = {'re': re}
    exec(compile(ast.Module([function], type_ignores=[]), 'build.py', 'exec'), scope)
    sample = [[0,'Char','【甲】'],[3,'Return',0],[4,'Char','「春」'],[7,'Event','\x01PAUSEMEDIA'],[8,'Event','\x01PAUSE\r\n'],[9,'Return',1],[10,'Char','風'],[11,'Event','MESEND']]
    assert [row['text'] for row in scope['pages']('sample',1,sample)] == ['甲「春」','風']
    print('PASS')
    sys.exit()
if not args.archive or not args.output or not __debug__:
    parser.error('需要 --archive 和 --output，禁用 Python 优化模式')
archive = args.archive.resolve(strict=True)
if hashlib.sha256(archive.read_bytes()).hexdigest() != '03c055a64f565b382248b00ea1ded0d48696961ef3c73c9aa32da12d7dce5ad4':
    parser.error('原包 SHA-256 不匹配')
args.output.mkdir()
with (args.output / 'game.exe').open('xb') as stream:
    subprocess.run([r'INPUT_PATH Files\7-Zip\7z.exe','e','-so',archive,r'megami1.1\女神の天秤.exe'], stdout=stream, check=True)
for command in (['scan.py'],['novel.py',archive],['build.py']):
    subprocess.run([sys.executable,'-B','-X','utf8',root / command[0],*command[1:]],cwd=args.output,check=True)
