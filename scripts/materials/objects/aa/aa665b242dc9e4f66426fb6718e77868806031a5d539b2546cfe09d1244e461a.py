# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
import argparse
import os
from pathlib import Path
import re
import zlib
CHUNK_SIZE = 1024 * 1024
SCRIPT_PREFIXES = (b'__', b'//')

def safe_stem(prefix, index):
    first_line = prefix.decode('utf-8', 'replace').lstrip('\r\n\t \ufeff').splitlines()[0][:100]
    first_line = first_line.removeprefix('__').strip()
    stem = ''.join((char if char.isalnum() or char in '_-' else '_' for char in first_line)).strip('_')
    return f"{index:05d}_{stem[:72] or 'script'}.was"

def unpack(dat_path, output_dir):
    dat_path = Path(dat_path)
    output_dir = Path(output_dir)
    if output_dir.exists() and any(output_dir.iterdir()):
        raise ValueError(f'output directory is not empty: {output_dir}')
    output_dir.mkdir(parents=True, exist_ok=True)
    file_size = dat_path.stat().st_size
    script_count = 0
    segment_count = 0
    offset = 0
    carry = b''
    with dat_path.open('rb') as source:
        header = source.read(4)
        offset = source.tell()
        while offset < file_size:
            inflater = zlib.decompressobj(-15)
            prefix = bytearray()
            pending_start = bytearray()
            script_stream = None
            script_name = None
            supplied = 0
            chunk = carry or source.read(CHUNK_SIZE)
            carry = b''
            if not chunk:
                break
            while True:
                supplied += len(chunk)
                pending = chunk
                while pending:
                    inflated = inflater.decompress(pending, CHUNK_SIZE)
                    pending = inflater.unconsumed_tail
                    if not inflated:
                        continue
                    if len(prefix) < 256:
                        prefix.extend(inflated[:256 - len(prefix)])
                    if script_stream is None and script_name is None:
                        pending_start.extend(inflated)
                        normalized = bytes(pending_start).lstrip(b'\r\n\t \xef\xbb\xbf')
                        if normalized.startswith(SCRIPT_PREFIXES):
                            script_name = safe_stem(bytes(pending_start), segment_count)
                            script_stream = (output_dir / script_name).open('wb')
                            script_stream.write(pending_start)
                            pending_start.clear()
                        elif len(pending_start) >= 256:
                            pending_start.clear()
                            script_name = ''
                    elif script_stream is not None:
                        script_stream.write(inflated)
                    if inflater.eof:
                        break
                if inflater.eof:
                    carry = inflater.unused_data
                    consumed = supplied - len(carry)
                    if script_stream is not None:
                        script_stream.close()
                        script_count += 1
                    elif script_name is None:
                        normalized = bytes(pending_start).lstrip(b'\r\n\t \xef\xbb\xbf')
                        if normalized.startswith(SCRIPT_PREFIXES):
                            script_name = safe_stem(bytes(pending_start), segment_count)
                            (output_dir / script_name).write_bytes(pending_start)
                            script_count += 1
                    if consumed <= 0:
                        raise ValueError(f'zero-length compressed segment at {offset:#x}')
                    offset += consumed
                    segment_count += 1
                    break
                chunk = source.read(CHUNK_SIZE)
                if not chunk:
                    raise ValueError(f'truncated segment {segment_count} at {offset:#x}')
            if not carry and source.tell() >= file_size:
                break
    if offset != file_size:
        raise ValueError(f'DAT stream coverage mismatch: consumed {offset}/{file_size} bytes')
    print(f'header={header.hex()} segments={segment_count} scripts={script_count} bytes={file_size}')

def main():
    parser = argparse.ArgumentParser(description='Stream-unpack HanaAwase WAS scripts from package.dat.')
    parser.add_argument('dat', type=Path)
    parser.add_argument('outdir', type=Path)
    args = parser.parse_args()
    unpack(args.dat, args.outdir)
if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, zlib.error) as error:
        raise SystemExit(f'ERROR: {error}')
