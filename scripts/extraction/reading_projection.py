"""Project explicitly classified utterances without discovering or changing boundaries."""

import argparse
import json


WRAPPERS = {'「': '」', '『': '』', '（': '）', '(': ')', '｢': '｣'}
KINDS = frozenset(('dialogue', 'thought', 'narration', 'choice'))


def has_complete_wrapper(text):
    if not text or text[0] not in WRAPPERS:
        return False
    expected = []
    for position, character in enumerate(text):
        if character in WRAPPERS:
            expected.append(WRAPPERS[character])
        elif character in WRAPPERS.values():
            if not expected or character != expected.pop():
                return False
            if not expected:
                return position == len(text) - 1
    return False


def project_utterance(parts, *, kind, name='', add_dialogue_quotes=False):
    """Accept one confirmed utterance, split at its already proven click boundaries.

    Names must already be unframed and display-verified. The caller classifies
    thoughts independently from dialogue and explicitly authorizes added quotes.
    No normalization, boundary inference, source parsing or file access occurs.
    """
    if isinstance(parts, str):
        raise TypeError('parts must be a sequence of confirmed click segments')
    segments = list(parts)
    if not segments or any(
        not isinstance(part, str) or not part.strip() or '\n' in part or '\r' in part
        for part in segments
    ):
        raise ValueError('segments must be nonempty single-line strings')
    if kind not in KINDS:
        raise ValueError('kind must be explicitly classified')
    if not isinstance(name, str) or '\n' in name or '\r' in name or (name and not name.strip()):
        raise ValueError('name must be empty or a nonblank single-line string')
    if kind in ('narration', 'choice') and name:
        raise ValueError('narration and choices cannot receive a speaker prefix')
    if not isinstance(add_dialogue_quotes, bool):
        raise TypeError('quote authorization must be a boolean')
    add_wrapper = (
        kind == 'dialogue' and add_dialogue_quotes
        and not has_complete_wrapper(''.join(segments))
    )
    if add_wrapper:
        segments[0] = '「' + segments[0]
        segments[-1] += '」'
    segments[0] = name + segments[0]
    return {
        'segments': segments,
        'merged': ''.join(segments),
        'transform': {'kind': kind, 'name_prefix': name, 'added_dialogue_quotes': add_wrapper},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--example', action='store_true', help='print a synthetic projection')
    mode.add_argument('--self-test', action='store_true', help='run in-memory synthetic tests')
    args = parser.parse_args()
    if args.self_test:
        import unittest
        from test_reading_projection import ReadingProjectionTests
        result = unittest.TextTestRunner(verbosity=2).run(
            unittest.defaultTestLoader.loadTestsFromTestCase(ReadingProjectionTests)
        )
        return 0 if result.wasSuccessful() else 1
    print(json.dumps(project_utterance(
        ['『約束』という', '言葉を覚えている。'], kind='dialogue',
        name='話者', add_dialogue_quotes=True,
    ), ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
