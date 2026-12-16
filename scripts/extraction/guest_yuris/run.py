import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from display import render

root = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description='迷い込んだゲストは？ v466，Python 3.11+ 标准库。仅支持已核验的本体与修正包组合。')
parser.add_argument('--self-test', action='store_true', help='仅校验源码和合成名札、空框、换行样例')
parser.add_argument('--source', type=Path, help='包含 mayo_1.00.zip 和 mayo_syu.zip 的目录')
parser.add_argument('--output', type=Path, help='尚不存在的独立输出目录')
args = parser.parse_args()
if not __debug__:
    parser.error('请关闭 Python 优化模式')
if args.self_test:
    for file in root.glob('*.py'):
        compile(file.read_bytes(), str(file), 'exec')
    for values, expected in [(['甲', '・乙', '\n', '「春', '\n', '風」'], ('甲・乙「春風」', '甲・乙')), (['\n'], ('', '')), (['庭に', '\n', '雪。'], ('庭に雪。', ''))]:
        assert render([{'value': value} for value in values]) == expected
    print('PASS')
    sys.exit()
if not args.source or not args.output:
    parser.error('需要 --source 和 --output')
source = args.source.resolve(strict=True)
config = json.loads((root / 'profile.json').read_text('utf8'))
for name, digest in config['archives'].items():
    with (source / name).open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != digest:
            parser.error(f'{name} SHA-256 不匹配')
args.output.mkdir()
subprocess.run([sys.executable, '-B', '-X', 'utf8', root / 'build.py'], cwd=args.output, env=dict(os.environ, GUEST_YURIS_INPUT=str(source)), check=True)
candidate = args.output / '候选' / '[PC-JP]迷い込んだゲストは？.txt'
if hashlib.sha256(candidate.read_bytes()).hexdigest() != config['expected']:
    raise ValueError('候选文本与该版验收基线不一致')
