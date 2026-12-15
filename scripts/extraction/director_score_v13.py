"""Decode one 1-based sprite channel in a Director v13 VWSC payload with 48-byte records."""
from struct import unpack_from


def channel_spans(body, channel):
    """Return inclusive (first_frame, last_frame, library, slot) spans, including gaps."""
    if len(body) < 24:
        raise ValueError('Truncated VWSC directory')
    base = 24 + 4 * unpack_from('>I', body, 16)[0]
    if base + 20 > len(body):
        raise ValueError('Missing score header')
    size, header, frames, version, stride, _, channels = unpack_from('>IIIHHHH', body, base)
    if (version, stride) != (13, 48) or not 1 <= channel <= channels:
        raise ValueError('Unsupported score layout or channel')
    limit = base + size
    if not 20 <= header <= size or limit > len(body) or frames > (size - header) // 2:
        raise ValueError('Invalid score bounds')
    state = bytearray((channels + 6) * stride)
    member_offset = (channel + 5) * stride + 4
    cursor = base + header
    spans = []
    for frame in range(1, frames + 1):
        if cursor + 2 > limit:
            raise ValueError('Missing frame length')
        end = cursor + unpack_from('>H', body, cursor)[0]
        cursor += 2
        if not cursor <= end <= limit:
            raise ValueError('Invalid frame bounds')
        while cursor < end:
            if end - cursor < 4:
                raise ValueError('Truncated delta header')
            length, offset = unpack_from('>HH', body, cursor)
            cursor += 4
            if offset + length > len(state) or cursor + length > end:
                raise ValueError('Invalid score delta')
            state[offset:offset + length] = body[cursor:cursor + length]
            cursor += length
        member = unpack_from('>HH', state, member_offset)
        if spans and spans[-1][2:] == member:
            spans[-1] = (spans[-1][0], frame, *member)
        else:
            spans.append((frame, frame, *member))
    if cursor != limit:
        raise ValueError('Unconsumed score bytes')
    return spans
