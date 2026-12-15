import argparse
import json
import re
import struct
from pathlib import Path
from source.verify_refs import inspect_scripts, scripts, decompress


def messages(text):
    name = pending = ''
    append = False
    for command in text.rstrip(';').split(';'):
        code, _, value = command.partition('(')
        if code == '_MTLK':
            name = value.split(',', 1)[1].strip('【】')
        if code == '_WTKY':
            append = False
        if not (code.startswith('_ZM') or code in ('_MSAD', '_SELR')):
            continue
        if code != '_MSAD' or not append:
            if pending.strip():
                yield pending.strip()
            pending = ''
        if code == '_SELR':
            yield value.split(',', 1)[1]
            append = False
            continue
        if code.startswith('_ZM'):
            pending, name = name, ''
        pending += re.sub(r'@n　　/$|@n|@w[789]|@e|\^', '', value)
        append = '@n' in value
    if pending.strip():
        yield pending.strip()


def main():
    parser = argparse.ArgumentParser(description='检查已提供的有效 MRG，按脚本统计候选消息，含回想，不写文件')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--self-test', action='store_true')
    mode.add_argument('--directory', type=Path)
    parser.add_argument('--config', type=Path, default=Path(__file__).with_name('config.json'))
    args = parser.parse_args()
    if not __debug__:
        parser.error('需要启用断言')
    config = json.loads(args.config.read_text(encoding='utf8'))
    if args.self_test:
        sample = '_MTLK(1,【甲】;_WAIT(;_ZM01(春^風@n;_WTFT(1;_MSAD(雨@n;_WTKY(;_MSAD(夏;_MSAD(秋;_SELR(0,冬;_SELR(1,冬;_MTLK(1,【乙】;'
        assert list(messages(sample)) == ['甲春風雨', '夏', '秋', '冬', '冬']
        packed = struct.pack('<4sIBH', b'MZX0', 2, 3, 0xBDBE)
        assert struct.unpack_from('<I', packed, 4)[0] == 2 and decompress(packed) == b'AB'
        print('PASS MZX0, names, waits, choices')
        return
    for archive in config['archives']:
        path = args.directory / archive
        report = inspect_scripts(path)
        counts = {}
        for key, text in scripts(path):
            if key in config['skip']:
                continue
            if key == config['debug_script']:
                text = text.partition('(' + config['debug_label'] + ';')[0]
            counts[key] = sum(1 for message in messages(text))
        print(json.dumps([archive, report['totals'], counts], ensure_ascii=False))


if __name__ == '__main__':
    main()
