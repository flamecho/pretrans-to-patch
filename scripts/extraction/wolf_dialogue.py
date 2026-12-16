import argparse
import re


def format_body(body, kind, edge='none'):
    if not body or '\n' in body or '\r' in body:
        raise ValueError('Expected a single nonempty display unit')
    if kind in ('thought', 'other') and edge == 'none':
        return body
    if kind != 'dialogue' or edge not in ('none', 'start', 'end'):
        raise ValueError('Invalid kind or quotation edge')
    if edge == 'start' and body.startswith('「'):
        body = body[1:]
    elif edge == 'end' and body.endswith('」'):
        body = body[:-1]
    elif edge != 'none':
        raise ValueError('Missing declared quotation edge')
    if not body or not re.fullmatch(r'(?:[^「」]|「[^「」]*」)+', body):
        raise ValueError('Review nested or unmatched quotation marks')
    if re.fullmatch(r'(?:「[^「」]*」)+', body):
        return body
    return '「' + body.replace('「', '『').replace('」', '』') + '」'


def self_test():
    cases = [('声', 'dialogue', 'none', '「声」'), ('（心）', 'thought', 'none', '（心）'),
             ('空', 'other', 'none', '空'), ('「甲」「乙」', 'dialogue', 'none', '「甲」「乙」'),
             ('「猫」と言う', 'dialogue', 'none', '「『猫』と言う」'),
             ('「前', 'dialogue', 'start', '「前」'), ('後」', 'dialogue', 'end', '「後」')]
    for body, kind, edge, expected in cases:
        if format_body(body, kind, edge) != expected:
            raise AssertionError(body)
    try:
        format_body('「未完', 'dialogue')
    except ValueError:
        return
    raise AssertionError('Unmatched quote accepted')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Format a classified display unit without its speaker.')
    parser.add_argument('--self-test', action='store_true')
    parser.add_argument('--kind', choices=['dialogue', 'thought', 'other'])
    parser.add_argument('--edge', choices=['none', 'start', 'end'], default='none')
    parser.add_argument('body', nargs='?')
    options = parser.parse_args()
    if options.self_test:
        self_test()
        print('PASS 8')
    elif options.body and options.kind:
        print(format_body(options.body, options.kind, options.edge))
    else:
        parser.error('Provide --kind and body, or --self-test')
