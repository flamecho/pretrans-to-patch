"""Lossless token codec derived from this title's first-stage x86 depacker.

This module reads/rebuilds the packed stage; it never executes a game or DLL.
The executable's own isolated CPU depacker is the independent validation path.
"""
import _ptp_source_config_2defc25e90 as _ptp_config
from dataclasses import dataclass
from pathlib import Path
import hashlib
import json

@dataclass(frozen=True)
class Token:
    kind: str
    start: int
    length: int
    value: int

class Reader:

    def __init__(self, data):
        self.data = data
        self.position = 0
        self.bits_left = 0
        self.tag = 0

    def byte(self):
        value = self.data[self.position]
        self.position += 1
        return value

    def bit(self):
        if not self.bits_left:
            self.tag = self.byte()
            self.bits_left = 8
        self.bits_left -= 1
        return self.tag >> self.bits_left & 1

    def gamma(self):
        value = 1
        while True:
            value = value << 1 | self.bit()
            if not self.bit():
                return value

class Writer:

    def __init__(self, first):
        self.data = bytearray([first])
        self.bits_left = 0
        self.tag_position = 0

    def byte(self, value):
        self.data.append(value)

    def bit(self, value):
        if not self.bits_left:
            self.tag_position = len(self.data)
            self.data.append(0)
            self.bits_left = 8
        self.bits_left -= 1
        self.data[self.tag_position] |= (int(value) & 1) << self.bits_left

    def gamma(self, value):
        assert value >= 2, value
        remaining = bin(value)[3:]
        for index, bit in enumerate(remaining):
            self.bit(int(bit))
            self.bit(index < len(remaining) - 1)

def decode(data, output_limit=16 * 1024 * 1024):
    reader = Reader(data)
    output = bytearray([reader.byte()])
    tokens = [Token('first', 0, 1, output[0])]
    previous_offset = None
    state = 2
    while True:
        start = len(output)
        if start > output_limit:
            raise ValueError('Decoded stage exceeded the configured bound')
        if not reader.bit():
            value = reader.byte()
            output.append(value)
            tokens.append(Token('literal', start, 1, value))
            state = 2
            continue
        if not reader.bit():
            offset = reader.gamma() - state
            state = 1
            if offset == 0:
                if previous_offset is None:
                    raise ValueError('Repeat offset used before initialization')
                offset = previous_offset
                length = reader.gamma()
                kind = 'repeat'
            else:
                offset = offset - 1 << 8 | reader.byte()
                previous_offset = offset
                length = reader.gamma()
                if offset >= 32000 or offset <= 127:
                    length += 2
                elif offset >= 1280:
                    length += 1
                kind = 'long'
        elif not reader.bit():
            packed = reader.byte()
            offset, low_bit = (packed >> 1, packed & 1)
            if not offset:
                tokens.append(Token('end', start, 0, low_bit))
                return (bytes(output), tokens, reader.position)
            previous_offset = offset
            state = 1
            length = 2 + low_bit
            kind = 'short'
        else:
            offset = 0
            for unused in range(4):
                offset = offset << 1 | reader.bit()
            output.append(output[-offset] if offset else 0)
            tokens.append(Token('tiny', start, 1, offset))
            state = 2
            continue
        if not 0 < offset <= len(output):
            raise ValueError(('Invalid copy offset', start, offset, length))
        for unused in range(length):
            output.append(output[-offset])
        tokens.append(Token(kind, start, length, offset))

def encode_with_tokens(desired, tokens):
    assert tokens[0].kind == 'first' and tokens[-1].kind == 'end'
    writer = Writer(desired[0])
    state = 2
    previous_offset = None
    altered_tokens = []

    def literal(value):
        nonlocal state
        writer.bit(0)
        writer.byte(value)
        state = 2
    for token in tokens[1:-1]:
        start, length, offset = (token.start, token.length, token.value)
        if token.kind == 'literal':
            literal(desired[start])
            continue
        if token.kind == 'tiny':
            expected = desired[start - offset] if offset else 0
            if desired[start] != expected:
                literal(desired[start])
                altered_tokens.append(start)
                continue
            for bit in (1, 1, 1):
                writer.bit(bit)
            for shift in (3, 2, 1, 0):
                writer.bit(offset >> shift)
            state = 2
            continue
        if any((desired[start + index] != desired[start + index - offset] for index in range(length))):
            for value in desired[start:start + length]:
                literal(value)
            altered_tokens.append(start)
            continue
        repeat_ok = token.kind == 'repeat' and previous_offset == offset and (state == 2)
        adjustment = 2 if offset >= 32000 or offset <= 127 else 1 if offset >= 1280 else 0
        use_short = token.kind == 'short'
        if not use_short and (not repeat_ok) and (length - adjustment < 2):
            if offset <= 127 and length in (2, 3):
                use_short = True
            else:
                for value in desired[start:start + length]:
                    literal(value)
                altered_tokens.append(start)
                continue
        if use_short:
            for bit in (1, 1, 0):
                writer.bit(bit)
            writer.byte(offset << 1 | length - 2)
        else:
            writer.bit(1)
            writer.bit(0)
            if repeat_ok:
                writer.gamma(state)
                writer.gamma(length)
            else:
                writer.gamma((offset >> 8) + 1 + state)
                writer.byte(offset & 255)
                writer.gamma(length - adjustment)
        previous_offset = offset
        state = 1
    for bit in (1, 1, 0):
        writer.bit(bit)
    writer.byte(0)
    return (bytes(writer.data), altered_tokens)

def main():
    work = Path(__file__).resolve().parent
    expected = (work / 'unpacked-stage-two.bin').read_bytes()
    candidates = list(Path(_ptp_config.value('input_344d980a14')).rglob('grimmDC.exe'))
    assert len(candidates) == 1
    executable = candidates[0].read_bytes()
    first_stage = (work / 'decrypted-first-stage.bin').read_bytes()
    packed = first_stage[504:] + executable[2662400:6328320]
    decoded, tokens, consumed = decode(packed)
    assert decoded == expected
    rebuilt, altered = encode_with_tokens(decoded, tokens)
    decoded_again, unused, consumed_again = decode(rebuilt)
    assert decoded_again == expected and consumed_again == len(rebuilt)
    stage = work / 'packed-stage-codec-test'
    stage.mkdir(exist_ok=True)
    (stage / 'roundtrip-packed.bin').write_bytes(rebuilt)
    report = {'decoded_bytes': len(decoded), 'decoded_sha256': hashlib.sha256(decoded).hexdigest(), 'original_compressed_bytes': consumed, 'available_bytes': len(packed), 'rebuilt_compressed_bytes': len(rebuilt), 'original_stream_exact_roundtrip': rebuilt == packed[:consumed], 'decoded_byte_exact_roundtrip': True, 'altered_backreferences': len(altered), 'token_count': len(tokens), 'game_launched': False, 'native_decompressor_validation_pending': True}
    (stage / 'codec-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))
if __name__ == '__main__':
    main()
