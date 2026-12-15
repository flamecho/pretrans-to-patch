"""Exercise the lesson reader with synthetic data only. No game files required."""
from struct import pack

from export import RUBY, literal
from reader import check, read_script


def fixture(opcode, target):
    code = pack('<BBH', opcode, 2, 0)
    arguments = pack('<HBBII', 0, 1, 0, 1, 0) + pack('<HBBII', 0, 0, 0, target, 1)
    header = pack('<4s7I', b'YSTB', 555, 1, 4, 24, 1, 4, 0)
    return header + code + arguments + b'X' + pack('<I', 99)


def main():
    for opcode in (11, 44, 55):
        result = read_script(fixture(opcode, 1), bytes(4))
        check(result[0][3][1][-1] == 1, 'boundary target')
    for opcode, target in ((44, 2), (108, 1)):
        try:
            read_script(fixture(opcode, target), bytes(4))
        except ValueError:
            continue
        raise AssertionError('invalid field accepted')
    check(RUBY.sub(r'\1', '≪甲／こう≫≪乙／・≫') == '甲乙', 'ruby')
    check(literal(b'M\x02\0\'\'') == '', 'empty literal')
    print('Synthetic field, literal and ruby checks passed')


if __name__ == '__main__':
    main()
