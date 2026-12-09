"""Read-only UTF-16LE+BOM EOL audit; does not discover a native reader contract."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def audit_bytes(data, *, expected):
    if expected not in ('CRLF', 'LF'):
        raise ValueError('Explicit CRLF or LF convention required')
    if not data.startswith(b'\xff\xfe') or len(data) % 2:
        raise ValueError('Expected an even-length UTF-16LE+BOM byte stream')
    text = data[2:].decode('utf-16-le', errors='strict')
    pairs = text.count('\r\n')
    bare_cr = text.count('\r') - pairs
    bare_lf = text.count('\n') - pairs
    normalized = text.replace('\r\n', '\n').replace('\r', '\n')
    valid = bare_cr == 0 and (bare_lf == 0 if expected == 'CRLF' else pairs == 0)
    return {'status': 'PASS' if valid else 'FAIL_EOL_CONVENTION', 'expected': expected,
            'bytes': len(data), 'crlf': pairs, 'bare_cr': bare_cr, 'bare_lf': bare_lf,
            'ends_with_line_break': text.endswith(('\r', '\n')),
            'normalized_utf8_sha256': hashlib.sha256(normalized.encode('utf-8')).hexdigest(),
            'raw_sha256': hashlib.sha256(data).hexdigest(), 'runtime_tested': False}


def read_bounded(path, max_bytes):
    if max_bytes < 2 or path.stat().st_size > max_bytes:
        raise ValueError('Input exceeds declared byte limit')
    with path.open('rb') as stream:
        data = stream.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValueError('Input grew beyond declared byte limit')
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', type=Path)
    parser.add_argument('--expect', choices=('CRLF', 'LF'), required=True)
    parser.add_argument('--compare-normalized-with', type=Path)
    parser.add_argument('--max-bytes', type=int, default=64 * 1024 * 1024)
    args = parser.parse_args()
    result = audit_bytes(read_bounded(args.path, args.max_bytes), expected=args.expect)
    if args.compare_normalized_with:
        before = audit_bytes(read_bounded(args.compare_normalized_with, args.max_bytes), expected=args.expect)
        same = before['normalized_utf8_sha256'] == result['normalized_utf8_sha256']
        result['normalized_text_identical_to_baseline'] = same
        if not same:
            result['status'] = 'FAIL_NORMALIZED_TEXT_CHANGED'
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result['status'] == 'PASS' else 1)


if __name__ == '__main__':
    main()
