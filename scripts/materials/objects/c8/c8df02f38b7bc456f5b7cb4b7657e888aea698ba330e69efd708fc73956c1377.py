"""Package only reviewed native replacements and documentation, versioned ZIP."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2acd589aad as _ptp_config
from project import *
import zipfile
from build_resources_current import write_checked, TITLE, BUILD, VERSION
OUT = Path(_ptp_config.value('input_cf1ce63eeb'))
NAME = '[NS-JP]忍び、恋うつつ_v1.1.0_简体中文补译排版_静态待验收_20261205.zip'
STAGE = WORK / 'release_stage_v1_1_0'
FONT_ROOT = ROOT / 'resources/fonts/Shinobi_NS_candidates_20261205'

def put(name, text):
    write_checked(STAGE / name, text.encode('utf-8') if isinstance(text, str) else text)

def main():
    resources = json.loads((WORK / 'build/resource_report.json').read_text('utf-8'))
    state = json.loads((WORK / 'wording_review/state.json').read_text('utf-8'))
    layout = json.loads((WORK / 'layout/report.json').read_text('utf-8'))
    identity = json.loads((WORK / 'source_identity.json').read_text('utf-8'))
    assert resources['version'] == VERSION and resources['scripts'] == 442
    runtime = sorted((p for p in (STAGE / 'atmosphere').rglob('*') if p.is_file()))
    assert len(runtime) == 4
    payloads = [{'path': p.relative_to(STAGE).as_posix(), 'bytes': p.stat().st_size, 'sha256': sha(p.read_bytes())} for p in runtime]
    put('SHA256SUMS.txt', ''.join((r['sha256'] + '  ' + r['path'] + '\n' for r in payloads)))
    readme = f"# 忍び、恋うつつ for Nintendo Switch 简体中文补译与排版 v{VERSION}\n\n这是静态检查版，等待实际显示验收。未启动游戏、模拟器或实机，runtime_tested: false。\n\n## 适用来源\n\n- Title ID：{TITLE}\n- 完整 Build ID：{BUILD}\n- 原始 main（压缩 NSO）SHA-256：545c11037e0efef9a1d313b3cbeb5e1c2689bd7d9722220413854a8c6210933c\n- 原始 XCI SHA-256：{identity['source']['sha256']}{_ptp_config.value('text_data_701960db9a')}"
    put('使用说明.md', readme)
    put('RUNTIME_FILES.txt', '\n'.join((r['path'] for r in payloads)) + '\n')
    fonts = json.loads((WORK / 'fonts_final/font_build_report.json').read_text('utf-8'))
    font_summary = [{k: v for k, v in row.items() if k in ('native', 'label', 'font', 'raster_size', 'baseline', 'outline', 'embolden', 'edge_softness', 'required', 'font_sha256', 'source_font_sha256', 'native_metrics_preserved', 'approved_ten_records_identical')} for row in fonts]
    manifest = {'game': '忍び、恋うつつ for Nintendo Switch', 'version': VERSION, 'platform': 'Nintendo Switch / Atmosphere', 'status': 'static-test-candidate-awaiting-acceptance', 'runtime_tested': False, 'title_id': TITLE, 'build_id': BUILD, 'source_identity': identity, 'payloads': payloads, 'wording_counts': state['counts'], 'display_groups': state['pages'], 'wording_sha256': state['frozen_pages_sha256'], 'layout': layout, 'fonts': font_summary, 'translation_source_note': 'User SQLite; donor notice states DeepSeek-V4.1-Flash unproofread MT. Direct model supplements recorded locally; no translation API called.', 'license_notices': ['ThirdParty/Fonts/source-han-sans/OFL.txt', 'ThirdParty/Fonts/source-han-serif/OFL.txt', 'ThirdParty/Translation/LICENSE'], 'cleanup_authorized': False}
    put('PATCH_MANIFEST.json', json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    for family in ('source-han-sans', 'source-han-serif'):
        put(f'ThirdParty/Fonts/{family}/OFL.txt', (FONT_ROOT / family / 'LICENSE.txt').read_bytes())
    put('ThirdParty/Fonts/来源与校验.json', (WORK / 'font_sources.json').read_bytes())
    for p in (WORK / 'donor_notices').iterdir():
        if p.is_file():
            put('ThirdParty/Translation/' + p.name, p.read_bytes())
    put('预览/已批准三套字体_十字对比.png', (WORK / 'font_previews/proposal_v2/三套字体_十字对比.png').read_bytes())
    put('预览/正文原生十字间距_非游戏截图.png', (WORK / 'font_previews/批准字体_原生正文十字间距.png').read_bytes())
    OUT.mkdir(parents=True, exist_ok=True)
    dest = OUT / NAME
    assert not dest.exists(), ('Versioned ZIP already exists; inspect before any write', str(dest))
    files = sorted((p for p in STAGE.rglob('*') if p.is_file()))
    with zipfile.ZipFile(dest, 'x', zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as package:
        for p in files:
            package.write(p, p.relative_to(STAGE).as_posix())
    report = {'path': str(dest), 'bytes': dest.stat().st_size, 'sha256': sha(dest.read_bytes()), 'files': len(files), 'runtime_files': payloads, 'runtime_tested': False, 'independent_readback_pending': True}
    dump('build/packaged_zip.json', report)
    progress('新版ZIP已写入指定NS成品目录，尚在独立回读验收；未覆盖旧成品、未清理工作目录。')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
