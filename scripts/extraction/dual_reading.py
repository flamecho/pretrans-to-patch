"""Render ordered source groups into a single reading view with a one-based layout map."""


def interleave(groups):
    output = []
    pages = []
    for group in groups:
        if isinstance(group, str):
            raise TypeError('Each group must contain lines, not a string')
        parts = list(group)
        if not parts or any(not line.strip() or '\n' in line or '\r' in line for line in parts):
            raise ValueError('Expected nonempty lines without embedded newlines')
        start = len(output) + 1
        output.extend(parts)
        if len(parts) > 1:
            output.append(''.join(parts))
            pages.append(dict(segments=list(range(start, len(output))), merged=len(output)))
    return output, {'pages': pages}
