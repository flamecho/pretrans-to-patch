"""Check the rebuilt GUI and independently apply its unchanged patch core."""
import _ptp_source_config_b9a5c4ec44 as _ptp_config
import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from intake import WORK, BASE, REPORT, record
EXE = WORK / 'build/patcher_dist/STARDUST_LOVERS_简体中文补丁.exe'
TEST = WORK / 'build/install_test'

def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', 'utf-8')

def verify_gui_interactions():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
    spec = importlib.util.spec_from_file_location('ui_revision', WORK / 'patcher.py')
    app = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(app)
    result = {'status': 'IN_PROGRESS', 'method': 'isolated GUI callbacks; no file written'}
    original_tk = tk.Tk
    selected = _ptp_config.value('input_ce22d946eb')
    messages, calls = ([], [])

    def fake_transform(source, output, progress):
        calls.append([source, output])
        progress(100, '验证完成')
        return {'output': output}

    def root_factory():
        root = original_tk()

        def children(widget):
            found = []
            for child in widget.winfo_children():
                found.append(child)
                found.extend(children(child))
            return found

        def begin():
            try:
                widgets = children(root)
                labels = [str(w.cget('text')) for w in widgets if isinstance(w, ttk.Label)]
                buttons = {str(w.cget('text')): w for w in widgets if isinstance(w, ttk.Button)}
                entries = [w for w in widgets if isinstance(w, ttk.Entry)]
                assert list(buttons) == ['浏览…', '生成汉化 ISO'] and len(entries) == 2
                assert root.title() == app.TITLE and 'v0.1.' not in '\n'.join(labels)
                for text in ('内部文件校验版', '兼容不同镜像布局', '请预留', '运行实测'):
                    assert text not in '\n'.join(labels)
                root.update_idletasks()
                for widget in widgets:
                    assert widget.winfo_ismapped()
                    assert widget.winfo_rootx() >= root.winfo_rootx()
                    assert widget.winfo_rooty() >= root.winfo_rooty()
                    assert widget.winfo_rootx() + widget.winfo_width() <= root.winfo_rootx() + root.winfo_width()
                    assert widget.winfo_rooty() + widget.winfo_height() <= root.winfo_rooty() + root.winfo_height()
                buttons['浏览…'].invoke()
                assert entries[0].get() == selected
                assert entries[1].get() == str(Path(selected).with_name('原版测试_简体中文.iso'))
                assert str(entries[1].cget('state')) == 'readonly'
                result.update({'labels': labels, 'buttons': list(buttons), 'default_output': entries[1].get(), 'client_size': [root.winfo_width(), root.winfo_height()], 'all_widgets_fit': True})
                buttons['生成汉化 ISO'].invoke()
                root.after(500, finish)
            except Exception as exc:
                result.update(status='FAIL', error=str(exc))
                root.destroy()

        def finish():
            try:
                bars = [w for w in children(root) if isinstance(w, ttk.Progressbar)]
                assert len(calls) == 1 and messages and (float(bars[0]['value']) == 100)
                result.update(status='PASS', progress_100_percent=True, source_and_output_passed_to_worker=True)
            except Exception as exc:
                result.update(status='FAIL', error=str(exc))
            finally:
                root.destroy()
        root.after(250, begin)
        return root
    tk.Tk = root_factory
    filedialog.askopenfilename = lambda **kwargs: selected
    messagebox.showinfo = lambda *args, **kwargs: messages.append(list(args))
    messagebox.showerror = lambda *args, **kwargs: messages.append(list(args))
    app.transform = fake_transform
    try:
        app.gui()
    finally:
        tk.Tk = original_tk
    assert result['status'] == 'PASS', result
    write_json(REPORT / '界面交互与布局核验.json', result)

def main():
    verify_gui_interactions()
    assert not TEST.exists()
    TEST.mkdir(parents=True)
    sys.path.append(str(BASE))
    import verify_compatibility as independent
    fixture = json.loads((REPORT.parent / 'v0.1.2/多布局测试输入核验.json').read_text('utf-8'))['cases'][-1]
    source = Path(fixture['path'])
    output = TEST / 'multiextent_简体中文.iso'
    before = independent.sha_file(source)
    result_path = TEST / 'apply_result.json'
    process = subprocess.run([str(EXE), '--apply', str(source), str(output), '--result-json', str(result_path)], timeout=600)
    assert process.returncode == 0
    applied = json.loads(result_path.read_text('utf-8'))
    assert applied['status'] == 'PASS'
    manifest = json.loads((BASE / 'build/release_inputs/manifest.json').read_text('utf-8'))
    files = independent.inventory(output)
    assert set(files) == {r['path'] for r in manifest['files']}
    for row in manifest['files']:
        assert files[row['path']]['sha256'] == row['target_sha256']
        assert files[row['path']]['size'] == row['size']
    raw = independent.compare_raw(source, output, independent.relative_ranges(files, manifest['segments']))
    assert raw['source_sha256'] == before
    assert raw['target_sha256'] == '7eb9238890c51208075b605aa4f1e69454eebc5b4f60874323f6f43d57334e9d'
    assert len(raw['independent_write_ranges']) == 5
    assert raw['independent_write_ranges'] == applied['write_ranges']
    result = {'status': 'PASS', 'exe_sha256': hashlib.sha256(EXE.read_bytes()).hexdigest(), 'input_layout': 'v012 verified relocated multiextent fixture', 'internal_files_checked': 15, 'all_target_files_identical_to_v011_and_v012': True, 'source_unchanged': True, 'raw_bytes': raw, 'runtime_tested': False}
    write_json(REPORT / '精简界面EXE隔离应用核验.json', result)
    record(_ptp_config.value('text_data_9e0a067d47'))
    print('GUI_INTERACTIONS_AND_FINAL_EXE_APPLICATION_PASS', flush=True)
if __name__ == '__main__':
    main()
