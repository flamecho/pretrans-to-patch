"""COPY/ZDATA delta codec and failure-safe application; standard library only.

This transforms already verified complete images. It does not rebuild ISO or
game containers and makes no claim about their layout or runtime correctness.
"""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import hashlib
import json
import os
import shutil
import struct
import tempfile
import zlib
from pathlib import Path
MAGIC = b'MIYAKO_DELTA_V1\x00'
PREFIX = struct.Struct('<16sQ')
COPY = struct.Struct('<QQ')
ZDATA = struct.Struct('<QQ32s')
HEADER_CAPACITY = 65536
BUFFER = 4 * 1024 * 1024
MAX_LITERAL = 8 * 1024 * 1024
FORMAT = 'miyako-copy-zdata-v1'
BUNDLE_FORMAT = 'miyako-psp-patcher-bundle-v1'

class PatchError(Exception):

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code

class PatchCancelled(PatchError):

    def __init__(self):
        super().__init__('CANCELLED', '已取消。未保留未完成的输出文件。')

def check_cancel(cancelled):
    if cancelled and cancelled():
        raise PatchCancelled()

def emit(progress, phase, done, total):
    if progress:
        progress(phase, done, total)

def stream_sha(stream, *, cancelled=None, progress=None, phase='hash'):
    stream.seek(0)
    total = os.fstat(stream.fileno()).st_size
    count = 0
    digest = hashlib.sha256()
    while True:
        check_cancel(cancelled)
        block = stream.read(BUFFER)
        if not block:
            break
        digest.update(block)
        count += len(block)
        emit(progress, phase, count, total)
    check_cancel(cancelled)
    return digest.hexdigest()

def file_sha(path):
    with Path(path).open('rb') as stream:
        return stream_sha(stream)

def exact_read(stream, size):
    data = stream.read(size)
    if len(data) != size:
        raise PatchError('TRUNCATED_PATCH', '补丁数据不完整。')
    return data

def valid_hash(value):
    return isinstance(value, str) and len(value) == 64 and all((c in '0123456789abcdef' for c in value))

def validate_manifest(manifest):
    if not isinstance(manifest, dict) or manifest.get('format') != BUNDLE_FORMAT:
        raise PatchError('BAD_MANIFEST', '补丁说明文件的格式无效。')
    for key in ('source', 'target', 'delta'):
        value = manifest.get(key)
        if not isinstance(value, dict) or type(value.get('size')) is not int or value['size'] <= 0 or (not valid_hash(value.get('sha256'))):
            raise PatchError('BAD_MANIFEST', '补丁版本或校验资料缺失。')
    filename = manifest['delta'].get('filename')
    if not isinstance(filename, str) or Path(filename).name != filename or '/' in filename or ('\\' in filename) or (filename in ('.', '..')):
        raise PatchError('BAD_MANIFEST', '补丁数据文件名无效。')

def same_path(source, output):
    if os.path.normcase(str(source.resolve())) == os.path.normcase(str(output.resolve())):
        return True
    return output.exists() and os.path.samefile(source, output)

def publish_no_replace(temporary, output):
    """Windows rename is same-volume atomic and refuses an existing target."""
    if os.name == 'nt':
        os.rename(temporary, output)
    else:
        os.link(temporary, output)
        os.unlink(temporary)

def _validate_header(header, manifest):
    if header.get('format') != FORMAT:
        raise PatchError('BAD_PATCH_HEADER', '不支持此补丁数据格式。')
    if any((header.get(key) != manifest[key] for key in ('source', 'target'))):
        raise PatchError('PATCH_IDENTITY_MISMATCH', '补丁数据与版本说明不一致。')
    if type(header.get('operations')) is not int or not 1 <= header['operations'] <= 10000000:
        raise PatchError('BAD_PATCH_HEADER', '补丁操作数量无效。')
    if not valid_hash(header.get('body_sha256')):
        raise PatchError('BAD_PATCH_HEADER', '补丁内部校验资料缺失。')

def apply_delta(source_path, output_path, delta_path, manifest, *, cancelled=None, progress=None):
    """Read the source only; expose output only after independent SHA checks.

    Cancellation is accepted until the final publication. A cancellation after
    that atomic commit is success, rather than a misleading cancelled result.
    """
    validate_manifest(manifest)
    source = Path(source_path).resolve(strict=True)
    output = Path(output_path).absolute()
    delta_path = Path(delta_path).resolve(strict=True)
    if not source.is_file():
        raise PatchError('BAD_SOURCE', '请选择原版 ISO 文件。')
    if same_path(source, output):
        raise PatchError('SAME_PATH', '输出文件不能与原版 ISO 相同。')
    if os.path.lexists(output):
        raise PatchError('OUTPUT_EXISTS', '输出文件已经存在，请另选一个文件名。')
    parent = output.parent.resolve(strict=True)
    if not parent.is_dir():
        raise PatchError('BAD_OUTPUT_DIRECTORY', '输出文件夹不存在。')
    output = parent / output.name
    if shutil.disk_usage(parent).free < manifest['target']['size'] + 16 * 1024 * 1024:
        raise PatchError('DISK_SPACE', '输出位置的可用空间不足。')
    temporary = None
    try:
        with source.open('rb') as original, delta_path.open('rb') as delta:
            if os.fstat(delta.fileno()).st_size != manifest['delta']['size'] or stream_sha(delta, cancelled=cancelled, progress=progress, phase='verify_patch') != manifest['delta']['sha256']:
                raise PatchError('PATCH_HASH_MISMATCH', '补丁数据已损坏，请重新取得补丁工具。')
            delta.seek(0)
            magic, header_size = PREFIX.unpack(exact_read(delta, PREFIX.size))
            if magic != MAGIC or not 1 <= header_size <= HEADER_CAPACITY:
                raise PatchError('BAD_PATCH_HEADER', '补丁数据头无效。')
            try:
                header = json.loads(exact_read(delta, header_size).decode('utf-8'))
            except (UnicodeError, json.JSONDecodeError) as error:
                raise PatchError('BAD_PATCH_HEADER', '补丁数据头无法读取。') from error
            _validate_header(header, manifest)
            if os.fstat(original.fileno()).st_size != manifest['source']['size'] or stream_sha(original, cancelled=cancelled, progress=progress, phase='verify_source') != manifest['source']['sha256']:
                raise PatchError('SOURCE_HASH_MISMATCH', '所选 ISO 不是本补丁支持的原版，请选择正确的日文原版。')
            check_cancel(cancelled)
            descriptor, temporary_name = tempfile.mkstemp(prefix=f'.{output.name}.', suffix='.miyako-part', dir=parent)
            temporary = Path(temporary_name)
            written = 0
            body_hash = hashlib.sha256()

            def read_body(count):
                data = exact_read(delta, count)
                body_hash.update(data)
                return data
            with os.fdopen(descriptor, 'wb') as destination:
                for _ in range(header['operations']):
                    check_cancel(cancelled)
                    opcode = read_body(1)
                    if opcode == b'C':
                        offset, length = COPY.unpack(read_body(COPY.size))
                        if not length or offset + length > manifest['source']['size'] or written + length > manifest['target']['size']:
                            raise PatchError('COPY_RANGE', '补丁的原版数据范围无效。')
                        original.seek(offset)
                        remaining = length
                        while remaining:
                            check_cancel(cancelled)
                            block = original.read(min(BUFFER, remaining))
                            if not block:
                                raise PatchError('SOURCE_TRUNCATED', '原版文件在处理时被截短，请重新选择原版。')
                            destination.write(block)
                            written += len(block)
                            remaining -= len(block)
                            emit(progress, 'apply', written, manifest['target']['size'])
                    elif opcode == b'Z':
                        length, compressed_size, expected = ZDATA.unpack(read_body(ZDATA.size))
                        if not 1 <= length <= MAX_LITERAL or not 1 <= compressed_size <= MAX_LITERAL + 65536 or written + length > manifest['target']['size']:
                            raise PatchError('DATA_RANGE', '补丁的新增数据长度无效。')
                        compressed = read_body(compressed_size)
                        decoder = zlib.decompressobj()
                        try:
                            block = decoder.decompress(compressed, length + 1)
                        except zlib.error as error:
                            raise PatchError('DATA_CORRUPT', '补丁的新增数据已损坏。') from error
                        if len(block) != length or not decoder.eof or decoder.unconsumed_tail or decoder.unused_data or (hashlib.sha256(block).digest() != expected):
                            raise PatchError('DATA_CORRUPT', '补丁的新增数据校验失败。')
                        check_cancel(cancelled)
                        destination.write(block)
                        written += len(block)
                        emit(progress, 'apply', written, manifest['target']['size'])
                    else:
                        raise PatchError('BAD_OPCODE', '补丁中出现未知的数据操作。')
                if delta.read(1) or written != manifest['target']['size'] or body_hash.hexdigest() != header['body_sha256']:
                    raise PatchError('BODY_MISMATCH', '补丁的数据范围或内部校验不一致。')
                destination.flush()
                os.fsync(destination.fileno())
            with temporary.open('rb') as result:
                if stream_sha(result, cancelled=cancelled, progress=progress, phase='verify_output') != manifest['target']['sha256']:
                    raise PatchError('OUTPUT_HASH_MISMATCH', '生成的文件未通过完整校验，未保留输出文件。')
            if os.fstat(original.fileno()).st_size != manifest['source']['size'] or stream_sha(original, cancelled=cancelled, progress=progress, phase='verify_source_final') != manifest['source']['sha256']:
                raise PatchError('SOURCE_CHANGED', '原版文件在处理期间发生变化，已中止生成。')
            check_cancel(cancelled)
            try:
                publish_no_replace(temporary, output)
            except FileExistsError as error:
                raise PatchError('OUTPUT_EXISTS', '输出文件名已被占用，未覆盖已有文件。') from error
            temporary = None
            emit(progress, 'complete', 1, 1)
            return {'status': 'PASS', 'output': str(output), 'size': manifest['target']['size'], 'sha256': manifest['target']['sha256'], 'source_open_mode': 'rb', 'atomic_no_replace_commit': True}
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError as error:
                raise PatchError('TEMP_CLEANUP_FAILED', f'未完成文件无法清理，请手动删除：{temporary}') from error

def create_delta(source_path, target_path, output_path, *, block_size=65536, expected_source=None, max_literal_fraction=0.35, max_payload_bytes=256 * 1024 * 1024):
    """Build an audited block-match delta; never includes the source image.

    Exact same-offset blocks are preferred. Other complete source blocks can
    be copied after relocation. Every hash-index match is byte-compared before
    it becomes COPY. Only changed unmatched bytes become compressed DATA.
    """
    source = Path(source_path).resolve(strict=True)
    target = Path(target_path).resolve(strict=True)
    output = Path(output_path).absolute()
    if not 512 <= block_size <= BUFFER or block_size & block_size - 1:
        raise ValueError('block_size must be a power of two between 512 and 4 MiB')
    if same_path(source, output) or same_path(target, output) or os.path.lexists(output):
        raise FileExistsError('Delta output must be a new distinct file')
    parent = output.parent.resolve(strict=True)
    temporary = None
    try:
        with source.open('rb') as original, target.open('rb') as translated:
            source_size = os.fstat(original.fileno()).st_size
            target_size = os.fstat(translated.fileno()).st_size
            if not source_size or not target_size:
                raise ValueError('Empty images are unsupported')
            index = {}
            source_digest = hashlib.sha256()
            offset = 0
            while (block := original.read(block_size)):
                source_digest.update(block)
                index.setdefault((len(block), hashlib.blake2s(block, digest_size=16).digest()), offset)
                offset += len(block)
            source_identity = {'size': source_size, 'sha256': source_digest.hexdigest()}
            if expected_source is not None and source_identity != expected_source:
                raise PatchError('SOURCE_HASH_MISMATCH', '构建所用原版与指定版本不符。')
            descriptor, temporary_name = tempfile.mkstemp(prefix=f'.{output.name}.', suffix='.building', dir=parent)
            temporary = Path(temporary_name)
            body_digest = hashlib.sha256()
            target_digest = hashlib.sha256()
            operations = 0
            copied = 0
            literal_count = 0
            pending_copy = None
            literals = bytearray()
            with os.fdopen(descriptor, 'w+b') as delta:
                delta.write(PREFIX.pack(MAGIC, HEADER_CAPACITY))
                delta.write(b' ' * HEADER_CAPACITY)

                def put(data):
                    delta.write(data)
                    body_digest.update(data)

                def flush_copy():
                    nonlocal operations, pending_copy
                    if pending_copy is not None:
                        put(b'C' + COPY.pack(*pending_copy))
                        operations += 1
                        pending_copy = None

                def flush_data():
                    nonlocal operations
                    if literals:
                        raw = bytes(literals)
                        compressed = zlib.compress(raw, 9)
                        put(b'Z' + ZDATA.pack(len(raw), len(compressed), hashlib.sha256(raw).digest()) + compressed)
                        operations += 1
                        literals.clear()
                target_offset = 0
                while (block := translated.read(block_size)):
                    target_digest.update(block)
                    match = None
                    if target_offset + len(block) <= source_size:
                        original.seek(target_offset)
                        if original.read(len(block)) == block:
                            match = target_offset
                    if match is None:
                        candidate = index.get((len(block), hashlib.blake2s(block, digest_size=16).digest()))
                        if candidate is not None:
                            original.seek(candidate)
                            if original.read(len(block)) == block:
                                match = candidate
                    if match is not None:
                        flush_data()
                        if pending_copy is not None and pending_copy[0] + pending_copy[1] == match:
                            pending_copy = (pending_copy[0], pending_copy[1] + len(block))
                        else:
                            flush_copy()
                            pending_copy = (match, len(block))
                        copied += len(block)
                    else:
                        flush_copy()
                        if len(literals) + len(block) > MAX_LITERAL:
                            flush_data()
                        literals.extend(block)
                        literal_count += len(block)
                    target_offset += len(block)
                flush_copy()
                flush_data()
                target_identity = {'size': target_offset, 'sha256': target_digest.hexdigest()}
                if target_offset != target_size or stream_sha(original) != source_identity['sha256'] or stream_sha(translated) != target_identity['sha256']:
                    raise PatchError('BUILD_INPUT_CHANGED', '构建输入在生成差分时发生变化。')
                if literal_count / target_size > max_literal_fraction or delta.tell() > max_payload_bytes:
                    raise PatchError('DELTA_TOO_LARGE', '差分包含过多完整数据，拒绝将其作为补丁封装；请改进差分匹配。')
                header = {'format': FORMAT, 'source': source_identity, 'target': target_identity, 'operations': operations, 'body_sha256': body_digest.hexdigest(), 'copied_bytes': copied, 'literal_bytes': literal_count, 'block_size': block_size}
                encoded = json.dumps(header, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
                if len(encoded) > HEADER_CAPACITY:
                    raise ValueError('Delta header exceeds reserved size')
                delta.seek(PREFIX.size)
                delta.write(encoded + b' ' * (HEADER_CAPACITY - len(encoded)))
                delta.flush()
                os.fsync(delta.fileno())
            publish_no_replace(temporary, output)
            temporary = None
            return {'format': BUNDLE_FORMAT, 'source': source_identity, 'target': target_identity, 'delta': {'filename': output.name, 'size': output.stat().st_size, 'sha256': file_sha(output)}, 'release_ready': False, 'runtime_tested': False, 'build_statistics': {'operations': operations, 'copied_bytes': copied, 'literal_bytes': literal_count, 'literal_fraction': literal_count / target_size, 'block_size': block_size}}
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
