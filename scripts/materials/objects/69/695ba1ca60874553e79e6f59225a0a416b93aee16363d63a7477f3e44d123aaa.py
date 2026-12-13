"""Build only soft-break changes from the verified shipped package."""
import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_c0680c9630'))
from wrap_common import *
from digit_scd import decompress_lzs, compress_lzs_literals, parse_container, iter_commands, parse_message
from build_revision_scripts import rewrite
import collections
import gzip
import zipfile
VERSION = '1.1.1'
RELEASE_NAME = '[NS-JP]数乱digit_v1.1.1_简体中文补丁_23字语义换行_20261206'

def commands(data):
    _, offset, size = parse_container(data)
    return list(iter_commands(data[offset:offset + size]))

def decode_message(payload):
    parsed = parse_message(payload)
    return (parsed['name'].decode('utf8').rstrip('\x00'), parsed['text'].decode('utf8').rstrip('\x00'))

def main():
    assert sha(BASELINE.read_bytes()) == BASELINE_SHA
    summary = json.loads((REPORT / 'layout-23-summary.json').read_text('utf8'))
    assert summary['unresolved'] == 0 and summary['counts']['pages'] == 35372
    review = json.loads((REPORT / 'semantic-review-freeze.json').read_text('utf8'))
    assert review['status'] == 'REVIEWED_AND_FROZEN'
    planned_raw = (WORK / 'planned-23-pages.json.gz').read_bytes()
    assert sha(planned_raw) == review['planned_pages_sha256']
    pages = json.loads(gzip.decompress(planned_raw))
    grouped = collections.defaultdict(list)
    for row in pages:
        grouped[row['file']].append(row)
    target = OUTPUT / (RELEASE_NAME + '.zip')
    assert not target.exists(), str(target)
    payload = {}
    build_audit = []
    with zipfile.ZipFile(BASELINE) as old:
        assert old.testzip() is None
        runtime = sorted((n for n in old.namelist() if n.startswith(PREFIX) and (not n.endswith('/'))))
        assert len(runtime) == 358
        for member in runtime:
            raw = old.read(member)
            filename = member.rsplit('/', 1)[-1]
            if '/romfs/Data/SCD/' not in member:
                payload[member] = raw
                continue
            rows = grouped[filename]
            plain = decompress_lzs(raw)
            original = commands(plain)
            messages = [(s, p) for s, e, op, p in original if op == 16]
            assert len(messages) == len(rows)
            updates = {}
            for (offset, message), row in zip(messages, rows, strict=True):
                name, text = decode_message(message)
                assert row['offset'] == offset and (name, text) == (row['name'], row['baseline'])
                assert row['wrapped'].replace('\\', '') == row['frozen']
                if row['wrapped'] != text:
                    updates[offset] = (name, row['wrapped'])
            built = rewrite(plain, updates) if updates else plain
            rebuilt = commands(built)
            inverse = {}
            cursor = 0
            for before, after in zip(original, rebuilt, strict=True):
                s, e, op, p = before
                ns, ne, nop, q = after
                assert op == nop
                if op != 16:
                    assert p == q
                    continue
                row = rows[cursor]
                cursor += 1
                assert decode_message(q) == (row['name'], row['wrapped'])
                b, a = (parse_message(p), parse_message(q))
                assert p[:b['name_length_position']] == q[:a['name_length_position']]
                assert b['name'] == a['name'] and b['padding'] == a['padding']
                inverse[ns] = decode_message(p)
            assert rewrite(built, inverse) == plain, filename
            output = compress_lzs_literals(built) if updates else raw
            assert decompress_lzs(output) == built
            payload[member] = output
            build_audit.append({'file': filename, 'messages': len(rows), 'changed_pages': len(updates), 'baseline_lzs_sha256': sha(raw), 'output_lzs_sha256': sha(output), 'inverse_baseline_exact': True, 'nonmessage_commands_identical': True, 'names_headers_padding_preserved': True})
        assert len(build_audit) == 355
        save(REPORT / 'script-build-validation.json', {'scripts': build_audit, 'script_count': 355, 'message_count': len(pages), 'changed_scripts': sum((a['changed_pages'] > 0 for a in build_audit)), 'changed_pages': sum((a['changed_pages'] for a in build_audit)), 'baseline_sha256': BASELINE_SHA, 'runtime_tested': False})
        entries = [{'path': name, 'bytes': len(data), 'sha256': sha(data)} for name, data in sorted(payload.items())]
        manifest = json.loads(old.read('文档/补丁构建清单.json').decode('utf8'))
        manifest.update(version=VERSION, created_at=now(), payload=entries, layout=summary, baseline={'path': str(BASELINE), 'bytes': BASELINE.stat().st_size, 'sha256': BASELINE_SHA}, revision_scope='Only op0x10 message soft-break markers, based on actualv1.1.0 package.', runtime_tested=False)
        readme = _ptp_config.value('text_data_5d9e26c28a')
        replacements = {'文档/安装说明.txt': readme.encode('utf8'), '文档/补丁构建清单.json': (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode('utf8'), '文档/layout-plan-summary.json': (REPORT / 'layout-23-summary.json').read_bytes(), '文档/本次排版语义复核.json': (REPORT / 'semantic-review-freeze.json').read_bytes()}
        docs = {n: old.read(n) for n in old.namelist() if n.startswith('文档/') and (not n.endswith('/'))}
        docs.update(replacements)
        with zipfile.ZipFile(target, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for name, data in sorted(payload.items()):
                archive.writestr(name, data)
            for name, data in sorted(docs.items()):
                archive.writestr(name, data)
            archive.writestr('SHA256SUMS.txt', ''.join((e['sha256'] + '  ' + e['path'] + '\n' for e in entries)))
    info = {'path': str(target), 'bytes': target.stat().st_size, 'sha256': sha(target.read_bytes()), 'version': VERSION, 'created_at': now(), 'final_zip_readback': 'pending', 'runtime_tested': False}
    save(REPORT / 'release-candidate.json', info)
    progress(f"v{VERSION}独立成品包已生成，355份脚本完成重建/逆变换，调整{sum((a['changed_pages'] for a in build_audit))}页；开始从最终ZIP独立回读核验。")
    print(json.dumps(info, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
