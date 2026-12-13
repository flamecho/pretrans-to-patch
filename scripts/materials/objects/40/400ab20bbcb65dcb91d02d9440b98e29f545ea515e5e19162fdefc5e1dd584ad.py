"""Title-specific reviewed clause boundaries, never a general Chinese segmenter."""
import json
import re
from project import WORK
UNIT = re.compile('.*?(?:[。！？；，、：,!?;:]+|(?<![A-Za-z0-9])[.]|[.](?![A-Za-z0-9]))[」』）】》”’]*|.+$')

def load_reviewed_clauses():
    originals = json.loads((WORK / 'managed_long_clauses.json').read_text('utf8'))
    result = {}
    for row in (WORK / 'managed_clause_cuts.tsv').read_text('utf8').splitlines():
        index, suffixes = row.split('\t')
        text = originals[int(index)]
        cuts = [0]
        start = 0
        for suffix in suffixes.split('|'):
            assert text.count(suffix) == 1, (index, suffix, text)
            point = text.index(suffix, start)
            cuts.append(point)
            start = point + len(suffix)
        cuts.append(len(text))
        assert cuts == sorted(set(cuts)), (index, cuts)
        result[text] = [text[a:b] for a, b in zip(cuts, cuts[1:])]
    assert len(result) == len(originals)
    return result

def glossary_lines(text, wrapper, width=360, size=13):
    reviewed = load_reviewed_clauses()
    atoms = []
    units = UNIT.findall(text)
    assert ''.join(units) == text
    for unit in units:
        if wrapper.width(unit, size) > width + 0.001:
            assert unit in reviewed, unit
            atoms.extend(reviewed[unit])
        else:
            atoms.append(unit)
    lines = []
    for atom in atoms:
        assert wrapper.width(atom, size) <= width + 0.001, atom
        if lines and wrapper.width(lines[-1] + atom, size) <= width + 0.001:
            lines[-1] += atom
        else:
            lines.append(atom)
    assert ''.join(lines) == text
    return lines
