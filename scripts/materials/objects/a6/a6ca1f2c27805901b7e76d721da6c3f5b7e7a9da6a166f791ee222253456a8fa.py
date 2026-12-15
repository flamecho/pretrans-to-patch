import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_8fbcba106e'))
from revision_common import *
import zipfile, shutil, hashlib, gzip
RELEASE_NAME = '[NS-JP]数乱digit_v1.1.0_简体中文补丁_字体加粗与排版_20261206'
DEST = Path(_ptp_config.value('input_4ed0f260e7'))
PAYLOAD = WORK / 'release_payload'

def main():
    target = DEST / (RELEASE_NAME + '.zip')
    assert not target.exists(), ('RELEASE_EXISTS', str(target))
    intake = json.loads((REPORT / 'source-baseline-intake.json').read_text('utf8'))
    font = json.loads((REPORT / 'full-font-bake-manifest.json').read_text('utf8'))
    verified = json.loads((REPORT / 'complete-font-independent-verification.json').read_text('utf8'))
    for face, check in zip(font['profiles'], verified['profiles'], strict=True):
        assert face['atlas_sha256'] == check['atlas_sha256'] and face['map_sha256'] == check['map_sha256']
    assert sha((WORK / 'release_CORE.dec').read_bytes()) == sha((WORK / 'release_CORE.readback.dec').read_bytes())
    scripts = json.loads((REPORT / 'script-build-validation.json').read_text('utf8'))
    assert scripts['count'] == 355 and scripts['messages'] == 35372
    layout = json.loads((REPORT / 'layout-plan-summary.json').read_text('utf8'))
    assert layout['unresolved'] == 0
    assert all((r['contextually_reviewed'] for r in json.loads((REPORT / 'layout-phrase-fallback-review.json').read_text('utf8'))))
    runtime = sorted((p for p in PAYLOAD.rglob('*') if p.is_file()))
    assert len(runtime) == 358 and all((p.relative_to(PAYLOAD).as_posix().startswith('atmosphere/contents/01009a60205de000/') for p in runtime))
    docs = WORK / 'release_documents'
    docs.mkdir(exist_ok=True)
    licenses = docs / 'licenses'
    licenses.mkdir(exist_ok=True)
    shared = ROOT / 'resources/fonts/DigitCandidates_20261206'
    for old, new in (('LICENSE.txt', 'SourceHanSerif_OFL-1.1.txt'), ('LICENSE-LXGWWenKai.txt', 'LXGWWenKai_OFL-1.1.txt')):
        shutil.copyfile(shared / old, licenses / new)
    with zipfile.ZipFile(intake['baseline']['path']) as z:
        (licenses / 'Translation_CC-BY-NC-ND-4.0.txt').write_bytes(z.read('LICENSE'))
    (docs / '译库原始说明.txt').write_text(intake['donor']['notices']['说明.txt'], encoding='utf8')
    shutil.copyfile(REPORT / 'font-provenance.json', docs / '字体来源与授权.json')
    for name in ('layout-plan-summary.json', 'native-ui-translation-ledger.json', 'core-text-translation-ledger.json', 'auxiliary-core-text-ledger.json'):
        shutil.copyfile(REPORT / name, docs / name)
    (docs / '安装说明.txt').write_text(_ptp_config.value('text_data_3693a572b7'), encoding='utf8')
    payload_entries = [{'path': p.relative_to(PAYLOAD).as_posix(), 'bytes': p.stat().st_size, 'sha256': sha(p.read_bytes())} for p in runtime]
    build = {'game': '数乱digit for Nintendo Switch', 'version': '1.1.0', 'created_at': now(), 'target': 'NS Atmosphere LayeredFS + ExeFS main', 'title_id': '01009A60205DE000', 'build_id': intake['native_build_id'], 'source': intake['source'], 'baseline': {k: intake['baseline'][k] for k in ('path', 'sha256', 'bytes')}, 'runtime_tested': False, 'font_preview_approved': True, 'source_and_old_release_modified': False, 'script_count': 355, 'message_count': 35372, 'layout': layout, 'fonts': [{'id': p['id'], 'face': p['face'], 'map_rows': p['output_rows'], 'atlas_sha256': p['atlas_sha256'], 'map_sha256': p['map_sha256'], 'approved_samples_identical': True, 'required_characters': p['required_characters']} for p in font['profiles']], 'payload': payload_entries, 'excluded': 'image-contained text; no runtime claim', 'translation_provenance': 'Supplied SQLite source declares unproofread machine translation; current-model gap translations logged separately.'}
    save(docs / '补丁构建清单.json', build)
    sums = ''.join((e['sha256'] + '  ' + e['path'] + '\n' for e in payload_entries))
    with zipfile.ZipFile(target, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9, allowZip64=True) as z:
        for p in runtime:
            z.write(p, p.relative_to(PAYLOAD).as_posix())
        for p in sorted(docs.rglob('*')):
            if p.is_file():
                z.write(p, '文档/' + p.relative_to(docs).as_posix())
        z.writestr('SHA256SUMS.txt', sums)
    info = {'path': str(target), 'bytes': target.stat().st_size, 'sha256': sha(target.read_bytes()), 'created_at': now(), 'runtime_tested': False, 'final_zip_readback': 'pending'}
    save(REPORT / 'release-candidate.json', info)
    progress(f"新版独立ZIP已生成：{target.name}，{info['bytes']:,}字节；旧版ZIP保留。现在直接从成品包进行结构、文字、字库和主程序回读核验，尚未标记最终通过。")
    print(json.dumps(info, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
