"""Exercise the final patcher's real Browse and Generate controls in isolation."""
import ctypes as ct
from pathlib import Path
import shutil
import subprocess
import time
from revision_support import BASE, WORK, progress, save
from verify_revision_release import EXE, PROJECT, VERIFY, load, sha

def main():
    target = VERIFY / 'gui_v2'
    target.mkdir()
    source = target / 'source.iso'
    shutil.copyfile(BASE / 'iso_compatibility_v1/metadata_tail.iso', source)
    output = source.with_stem(source.stem + '_简体中文')
    api = load('alice_revision_gui_api', BASE / 'verify_gui_generation.py')
    existing = {w['hwnd'] for w in api.windows()}
    process = subprocess.Popen([str(EXE)])
    root = api.wait_for(lambda: next((w for w in api.windows() if w['text'] == api.TITLE and w['hwnd'] not in existing), None))

    def buttons_ready():
        candidates = []
        for child in api.windows(root['hwnd']):
            left, top, right, bottom = child['rect']
            width, height = (right - left, bottom - top)
            if 2.8 <= width / max(1, height) <= 4.2 and right > root['rect'][0] + (root['rect'][2] - root['rect'][0]) * 0.8 and (20 <= height <= 50):
                candidates.append(child)
        return sorted(candidates, key=lambda w: w['rect'][1]) if len(candidates) == 2 else None
    buttons = api.wait_for(buttons_ready)
    api.click(buttons[0]['hwnd'])
    dialog = api.wait_for(lambda: next((w for w in api.windows() if w['text'] == '选择未修改的日版 ISO' and w['pid'] == root['pid']), None))
    edit = api.wait_for(lambda: next((w for w in api.windows(dialog['hwnd']) if w['class'] == 'Edit' and w['id'] in (1001, 1148)), None))
    text = ct.create_unicode_buffer(str(source))
    api.USER.SendMessageW(edit['hwnd'], 12, 0, ct.addressof(text))
    api.USER.PostMessageW(dialog['hwnd'], 273, 1, api.USER.GetDlgItem(dialog['hwnd'], 1))
    api.wait_for(lambda: not any((w['hwnd'] == dialog['hwnd'] for w in api.windows())))
    time.sleep(0.4)
    api.screenshot(root['hwnd'], target / 'patcher_window.png')
    api.click(buttons[1]['hwnd'])
    done = api.wait_for(lambda: next((w for w in api.windows() if w['pid'] == root['pid'] and w['text'] in ('已完成', '未完成', '请选择文件')), None), 120)
    assert done['text'] == '已完成', done
    api.screenshot(root['hwnd'], target / 'patcher_generation_complete.png')
    confirm = next((child for child in api.windows(done['hwnd']) if child['class'] == 'Button' and child['text'] in ('确定', 'OK')), None)
    if confirm:
        api.click(confirm['hwnd'])
    else:
        api.USER.PostMessageW(done['hwnd'], 273, 1, 0)
    api.wait_for(lambda: not any((w['hwnd'] == done['hwnd'] for w in api.windows())), 20)
    api.USER.PostMessageW(root['hwnd'], 16, 0, 0)
    assert process.wait(timeout=30) == 0
    import json
    manifest = json.loads((PROJECT / 'manifest.json').read_text('utf-8'))
    rows = [{'path': r['path'], 'size': r['target_size'], 'sha256': r['target_sha256']} for r in manifest['files']]
    views = api.assert_inventory(output, rows)
    report = {'status': 'PASS', 'exe_sha256': sha(EXE), 'actual_browse_button_used': True, 'actual_generate_button_used': True, 'output_default_name_verified': True, 'output': str(output), 'all_target_files_independently_verified': len(rows), 'views': views, 'success_dialog_closed': True, 'normal_window_close': True, 'runtime_tested': False, 'game_or_emulator_launched': False}
    save(target / 'result.json', report)
    progress('实际补丁工具的浏览和生成按钮已完成隔离ISO生成，成功弹窗与主窗口正常关闭，全部45个目标文件独立回读通过。未启动游戏。')
    print(report)
if __name__ == '__main__':
    main()
