"""Check one-message-per-wait KUV calls from parse_kuv, one script at a time."""
import argparse


def audit(calls):
    pending = None
    pairs = []
    for call in calls:
        command = call['command']
        offset = call['offset']
        if command in ('NameMess', 'GuideMess'):
            if pending is not None:
                raise ValueError(f'multiple messages before wait at {offset}')
            pending = offset
            text = call['arguments'][-1]
            if '#KW' not in text:
                continue
            if text.partition('#KW')[2].strip():
                raise ValueError(f'inline wait has trailing data at {offset}')
            pairs.append((pending, offset, '#KW'))
            pending = None
        elif command == 'KW':
            if pending is None:
                raise ValueError(f'empty wait at {offset}')
            pairs.append((pending, offset, 'KW'))
            pending = None
        elif command == 'SltRun' and pending is not None:
            raise ValueError(f'unresolved prompt at {offset}')
    if pending is not None:
        raise ValueError(f'unconsumed message at {pending}')
    return pairs


def self_test():
    message = dict(command='NameMess', offset=0, arguments=['甲', '前'])
    wait = dict(command='KW', offset=12)
    inline = dict(command='GuideMess', offset=24, arguments=['後#KW\r\n'])
    assert audit([message, wait, inline]) == [(0, 12, 'KW'), (24, 24, '#KW')]
    for case in ([wait], [message], [message, inline], [dict(inline, arguments=['前#KW後'])],
                 [message, dict(command='SltRun', offset=8)]):
        try:
            audit(case)
        except ValueError:
            continue
        raise AssertionError(case)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-test', action='store_true', help='run synthetic cases without game files')
    if parser.parse_args().self_test:
        self_test()
        print('PASS')
    else:
        parser.print_help()
