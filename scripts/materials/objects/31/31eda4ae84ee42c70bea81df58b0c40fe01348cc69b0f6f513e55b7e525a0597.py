"""Exercise actual shipped GUI without starting a game or emulator."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
import ctypes as ct
from ctypes import wintypes as wt
import json
from pathlib import Path
import sys

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--padding', type=Path)
    parser.add_argument('--reordered', type=Path)
    parser.add_argument('--canonical-sha256')
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--single', action='store_true')
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    sys.path.insert(0, str(args.manifest.resolve().parent))
    from gui_harness import Gui, inspect_pe, sha, user
    from iso_verify import verify_output
    if args.resume:
        assert (args.work / 'gui_verification.json').is_file()
    else:
        args.work.mkdir(exist_ok=False)
    manifest = json.loads(args.manifest.read_text('utf-8'))
    inputs = [args.source] + ([args.padding] if args.padding else []) + ([args.reordered] if args.reordered else [])
    before = {str(path): (sha(path), path.stat().st_mtime_ns) for path in inputs}
    proof = dict(pe=inspect_pe(args.exe), cases={}, game_runtime_tested=False, runtime_tested=False)
    if args.resume:
        previous = json.loads((args.work / 'gui_verification.json').read_text('utf-8'))
        assert previous['pe'] == proof['pe']
        proof = previous
        proof['resumed_after_screenshot_failure'] = 'Third output passed complete independent ISO verification; target-window DIB allocation failed. Completed applications reused by recorded hashes.'
    proof['phase_input_hashes_and_mtimes_before'] = before

    def save():
        (args.work / 'gui_verification.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2), encoding='utf-8')
    gui = Gui(args.exe)
    try:
        title = ct.create_unicode_buffer(256)
        user.GetWindowTextW(gui.hwnd, title, len(title))
        assert title.value == 'Jewelic Nightmare 简体中文补丁'
        assert not user.IsWindowVisible(gui.controls[1010])
        if not args.single and (not args.resume):
            gui.choose_dialog_path(1003, '选择原版 Jewelic Nightmare 日版 ISO（ULJM06326）', args.source)
            assert gui.text(1002) == str(args.source.with_name(args.source.stem + '_简体中文.iso'))
            choice = args.work / 'canonical_汉化.iso'
            gui.choose_dialog_path(1004, '选择汉化 ISO 的新文件名（不会覆盖已有文件）', choice)
            assert gui.text(1002) == str(choice)
            proof['cases']['browse_and_custom_output'] = dict(passed=True)
        for label, source in [('canonical', args.source), ('padding', args.padding), ('reordered', args.reordered)]:
            if source is None:
                continue
            target = args.work / (label + '_汉化.iso')
            if args.resume and proof['cases'].get(label, {}).get('passed'):
                assert target.exists() and sha(target) == proof['cases'][label]['independent']['sha256']
                print('REUSED verified application: ' + label, flush=True)
                continue
            result = gui.apply(source, target)
            assert '完成：' in result['status'] and result['open_output_enabled'], result
            assert result['progress'][-1]['percent'] == 100
            result['independent'] = verify_output(source, target, manifest)
            if label == 'canonical' and args.canonical_sha256:
                assert result['independent']['sha256'] == args.canonical_sha256
            proof['cases'][label] = dict(passed=True, **result)
            try:
                gui.screenshot(args.work / (label + '_完成.png'))
            except AssertionError as error:
                proof.setdefault('screenshot_limitations', []).append(dict(case=label, reason=str(error)))
            save()
            print('PASS actual GUI application: ' + label, flush=True)
        if not args.single:
            target = args.work / '不得生成.iso'
            result = gui.apply(args.work / '不存在.iso', target)
            assert '无法打开原版 ISO' in result['log'] and (not target.exists())
            assert user.IsWindowVisible(gui.controls[1010])
            proof['cases']['missing_source_error'] = dict(passed=True, **result)
            sentinel = args.work / '已存在.iso'
            sentinel.write_bytes(b'Never overwrite an existing output.\n')
            unchanged = (sha(sentinel), sentinel.stat().st_mtime_ns)
            result = gui.apply(args.source, sentinel)
            assert '已存在' in result['log'] and (sha(sentinel), sentinel.stat().st_mtime_ns) == unchanged
            proof['cases']['existing_output_protected'] = dict(passed=True, **result)
            result = gui.apply(args.source, args.source)
            assert '必须不同' in result['log']
            proof['cases']['original_overwrite_rejected'] = dict(passed=True, **result)
            canceled = args.work / '主动取消.iso'
            result = gui.apply(args.source, canceled, cancel_at=32)
            assert result['cancel_sent'] and '已取消' in result['status'] and (not canceled.exists())
            proof['cases']['cancel_copy'] = dict(passed=True, **result)
            patched = args.work / 'canonical_汉化.iso'
            result = gui.apply(patched, args.work / '不得重复汉化.iso')
            assert '完成：' not in result['status'] and (not (args.work / '不得重复汉化.iso').exists())
            proof['cases']['patched_input_rejected'] = dict(passed=True, **result)
    finally:
        save()
        gui.close()
    proof['source_hashes_and_mtimes_preserved'] = all(((sha(path), path.stat().st_mtime_ns) == before[str(path)] for path in inputs))
    assert proof['source_hashes_and_mtimes_preserved']
    proof['all_passed'] = True
    save()
    print('ALL GUI AND ISO CHECKS PASSED', flush=True)
if __name__ == '__main__':
    main()
