"""Run original UTF8/SJIS conversion over the entire required character set."""
import hashlib
import json
from pathlib import Path
import time
from probe_native_layout import NativeProbe
WORK = Path(__file__).resolve().parent

def main():
    fonts = json.loads((WORK / 'fonts_ready/proof.json').read_text('utf-8'))
    native = (WORK / 'native_ready/main.patched.flat').read_bytes()
    table = (WORK / 'fonts_ready/UNICODE_SJIS').read_bytes()
    probe = NativeProbe(native=native, unicode_table=table)
    characters = sorted(fonts['character_encoding'])
    checked = 0
    start = time.monotonic()
    for offset in range(0, len(characters), 96):
        text = ''.join(characters[offset:offset + 96])
        expected_for = lambda c: b'\x81_' if c == '\\' else bytes.fromhex(fonts['character_encoding'][c])
        expected = b''.join((expected_for(c) for c in text))
        status, actual = probe.encode(text)
        if actual != expected or status != 0:
            errors = []
            for char in text:
                char_status, value = probe.encode(char)
                want = expected_for(char)
                if char_status or value != want:
                    errors.append({'char': char, 'status': char_status, 'actual': value.hex(), 'expected': want.hex()})
            raise AssertionError(errors)
        checked += len(text)
        if checked % 384 == 0:
            print('Native UTF8 conversion checked', checked, flush=True)
    report = {'status': 'PASS', 'required_characters_checked': checked, 'function': 'original A64 0x83cf0', 'native_flat_sha256': hashlib.sha256(native).hexdigest(), 'unicode_table_sha256': hashlib.sha256(table).hexdigest(), 'original_utf8_backslash_display_exception': '815f; raw SCR2 escape byte remains 5c', 'seconds': time.monotonic() - start, 'translation_service_calls': 0, 'runtime_tested': False}
    (WORK / 'native_encoding_cpu_proof.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False))
if __name__ == '__main__':
    main()
