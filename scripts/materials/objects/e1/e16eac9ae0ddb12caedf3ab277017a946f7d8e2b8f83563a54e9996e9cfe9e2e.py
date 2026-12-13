"""Individual semantic decisions for the 84 initial width failures."""
import _ptp_source_config_0a3046901b as _ptp_config
import re
DECISIONS = _ptp_config.value('decisions_240d2efd8b')

def reviewed(index, text, width):
    if index in DECISIONS:
        result = DECISIONS[index].replace('|', '\n')
        assert result.replace('\n', '') == text, (index, text)
        return (result, 'individual_semantic_review')
    for unit in ('别来', '杀了你', '去死', '诅咒你'):
        if re.fullmatch('「(?:' + unit + ')+……」', text):
            pieces = ['「'] + [unit] * ((len(text) - 4) // len(unit)) + ['……」']
            assert ''.join(pieces) == text
            rows = ['']
            for piece in pieces:
                if width(rows[-1] + piece) > 1410 and rows[-1]:
                    rows.append('')
                rows[-1] += piece
            return ('\n'.join(rows), 'reviewed_repeated_complete_words')
    assert '…' * 20 in text, (index, text)
    pieces = re.findall('\\[(?:主人公氏名|主人公苗字|主人公愛称|主人公)\\]|……|[！？，。!?,.;；:：）)》〉」』】”’～]+|.', text)
    rows = ['']
    for pos, piece in enumerate(pieces):
        if width(rows[-1] + piece) > 1410 and rows[-1]:
            if re.fullmatch('[！？，。!?,.;；:：）)》〉」』】”’～]+', piece):
                match = re.search('(……[！？，。!?,.;；:：）)》〉」』】”’～]*)$', rows[-1])
                assert match, (index, rows[-1], piece)
                carry = match[1]
                rows[-1] = rows[-1][:-len(carry)]
                rows.append(carry)
            else:
                rows.append('')
        rows[-1] += piece
    if len(rows) > 1 and rows[-1] in ('」', '！」', '？」'):
        rows[-1] = rows[-2][-2:] + rows[-1]
        rows[-2] = rows[-2][:-2]
    return ('\n'.join(rows), 'reviewed_long_pause_continuation')
