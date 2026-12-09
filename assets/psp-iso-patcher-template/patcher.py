"""Content-identified PSP patcher; the current ISO supplies every file position."""
from pathlib import Path
import argparse
import hashlib
import json
import queue
import sys
import threading
import zipfile
import zlib
from iso_files import ISOImage, canonical, BLOCK

ASSET_ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
CONFIG = json.loads((ASSET_ROOT / "patcher_config.json").read_text("utf-8"))
TITLE = CONFIG["title"]
DISC_ID = CONFIG["disc_id"]
FORMAT = "PSP_ISO_FILE_XOR_ZLIB_V1"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def payload_path():
    return ASSET_ROOT / "payload.zip"


def read_payload(path=None):
    selected = Path(path or payload_path())
    with selected.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    require(actual == CONFIG["payload_sha256"], "补丁数据身份不匹配。")
    with zipfile.ZipFile(selected) as archive:
        require(archive.testzip() is None, "补丁内容校验失败。")
        names = archive.namelist()
        require(len(names) == len(set(names)), "补丁内存在重复项目。")
        manifest = json.loads(archive.read("manifest.json"))
        require(manifest["format"] == FORMAT, "补丁格式不匹配。")
        files = {r["path"]: r for r in manifest["files"]}
        require(len(files) == len(manifest["files"]) and files, "补丁文件清单无效。")
        require(all(canonical(p) == p and r["size"] >= 0 for p, r in files.items()), "补丁文件路径无效。")
        previous, segments = {}, []
        expected = {"manifest.json"}
        for entry in manifest["segments"]:
            file = entry["file"]
            require(file in files, "差分缺少对应文件。")
            start, size = entry["relative_offset"], entry["size"]
            require(0 <= previous.get(file, 0) <= start and size > 0 and start + size <= files[file]["size"], "文件内差分范围无效。")
            previous[file] = start + size
            require(entry["payload"] not in expected, "差分项目重复。")
            expected.add(entry["payload"])
            blob = archive.read(entry["payload"])
            require(sha(blob) == entry["compressed_sha256"], "压缩差分校验失败。")
            delta = zlib.decompress(blob)
            require(len(delta) == size and sha(delta) == entry["xor_sha256"], "差分校验失败。")
            segments.append((entry, delta))
        require(set(names) == expected, "补丁项目清单不一致。")
    return manifest, segments


def validate_files(iso, manifest, target=False, progress=lambda p, text: None):
    expected = {r["path"]: r for r in manifest["files"]}
    missing, extra = set(expected) - set(iso.files), set(iso.files) - set(expected)
    if missing or extra:
        detail = ("缺少：" + "、".join(sorted(missing))) if missing else ("多出：" + "、".join(sorted(extra)))
        raise ValueError("ISO 内部文件清单不匹配。" + detail)
    for path, info in expected.items():
        require(iso.files[path]["size"] == info["size"], "ISO 内部文件大小不匹配：" + path)
    total, done, results = sum(r["size"] for r in expected.values()), 0, []

    def tick(size):
        nonlocal done
        done += size
        progress(done / total if total else 1, "正在核对内部游戏文件……")

    for path in sorted(expected):
        digest = iso.digest(path, tick)
        wanted = expected[path]["target_sha256" if target else "source_sha256"]
        require(digest == wanted, ("汉化文件校验失败：" if target else "ISO 内部文件内容不匹配：") + path)
        results.append({"path": path, "size": expected[path]["size"], "sha256": digest, "spans": iso.files[path]["spans"]})
    return results


def inspect_source(source, payload=None):
    manifest, _ = read_payload(payload)
    with ISOImage(source) as iso:
        files = validate_files(iso, manifest)
        return {"status": "PASS_INTERNAL_FILES", "iso_size": iso.size, "files_checked": len(files), "files": files,
                "compatibility": "internal file paths, sizes and SHA256; ISO size, padding, timestamps and LBAs are not identity checks"}


def transform(source, target, report=lambda value, text: None, payload=None):
    source, target = Path(source).resolve(), Path(target).resolve()
    if source == target:
        raise ValueError("原版与输出文件必须使用不同路径。")
    if target.exists():
        raise FileExistsError("输出文件已经存在，请另选一个新文件名。")
    manifest, segments = read_payload(payload)
    with ISOImage(source) as original:
        report(0, "正在读取当前镜像的文件目录……")
        validated = validate_files(original, manifest, progress=lambda p, s: report(p * 25, s))
        physical_writes = []
        for entry, delta in segments:
            physical_writes.extend(original.slices(entry["file"], entry["relative_offset"], entry["size"]))
        allowed = sorted((p, p + n) for p, n in physical_writes)
        require(all(a[1] <= b[0] for a, b in zip(allowed, allowed[1:])), "实际写入范围重叠。")
        original.stream.seek(0)
        with target.open("xb") as output:
            done = 0
            for block in iter(lambda: original.stream.read(BLOCK), b""):
                require(output.write(block) == len(block), "复制镜像失败。")
                done += len(block)
                report(25 + 35 * done / original.size, "正在复制当前镜像……")
        require(target.stat().st_size == original.size, "输出大小与输入镜像不一致。")
        with target.open("r+b") as output:
            for i, (entry, delta) in enumerate(segments):
                current = original.read(entry["file"], entry["relative_offset"], entry["size"], stream=output)
                require(sha(current) == entry["source_sha256"], "复制后的内部数据不匹配：" + entry["file"])
                edited = bytes(a ^ b for a, b in zip(current, delta))
                require(sha(edited) == entry["target_sha256"], "汉化差分结果不匹配。")
                cursor = 0
                for physical, length in original.slices(entry["file"], entry["relative_offset"], entry["size"]):
                    output.seek(physical)
                    require(output.write(edited[cursor:cursor + length]) == length, "写入汉化文件失败。")
                    cursor += length
                report(60 + 10 * (i + 1) / len(segments), "正在按实际文件位置写入汉化资源……")
            output.flush()
        with ISOImage(target) as patched:
            require(patched.files == original.files and patched.metadata == original.metadata, "输出镜像布局发生变化。")
            validate_files(patched, manifest, target=True, progress=lambda p, s: report(70 + p * 20, "正在核对汉化后的内部文件……"))
        # Also prove that timestamps, padding, directories and every unrelated
        # byte remain as they appeared in this particular input image.
        digest, input_digest, outside, cursor = hashlib.sha256(), hashlib.sha256(), 0, 0
        original.stream.seek(0)
        with target.open("rb") as output:
            while True:
                a, b = original.stream.read(BLOCK), output.read(BLOCK)
                require(len(a) == len(b), "输入输出镜像长度不一致。")
                if not a:
                    break
                input_digest.update(a)
                digest.update(b)
                left = 0
                for start, end in allowed:
                    lo, hi = max(cursor, start), min(cursor + len(a), end)
                    if lo < hi:
                        require(a[left:lo - cursor] == b[left:lo - cursor], "差分以外的数据发生变化。")
                        outside += lo - cursor - left
                        left = hi - cursor
                require(a[left:] == b[left:], "差分以外的数据发生变化。")
                outside += len(a) - left
                cursor += len(a)
                report(90 + 10 * cursor / original.size, "正在检查镜像布局与未改动数据……")
        require(cursor == original.size, "输出镜像不完整。")
        report(100, "制作完成，内部文件和未改动数据均通过校验。")
        return {"output": str(target), "size": original.size, "sha256": digest.hexdigest(),
                "input_sha256_informational_only": input_digest.hexdigest(), "source_modified": False,
                "verified_internal_files": len(validated), "write_ranges": [{"offset": a, "size": b - a} for a, b in allowed],
                "outside_write_ranges_unchanged_bytes": outside, "input_layout_preserved": True,
                "whole_iso_hash_used_for_compatibility": False}


def main():
    parser = argparse.ArgumentParser(description=TITLE)
    parser.add_argument("--apply", nargs=2, metavar=("SOURCE", "OUTPUT"))
    parser.add_argument("--verify", metavar="SOURCE")
    parser.add_argument("--self-check", action="store_true")
    parser.add_argument("--gui-self-test", type=Path)
    parser.add_argument("--result-json", type=Path)
    args = parser.parse_args()
    if not (args.apply or args.verify or args.self_check):
        gui(args.gui_self_test)
        return 0
    result, code = None, 0
    try:
        if args.self_check:
            manifest, segments = read_payload()
            result = {"status": "PASS_EMBEDDED_PAYLOAD", "files": len(manifest["files"]), "segments": len(segments), "format": FORMAT}
        elif args.verify:
            result = inspect_source(args.verify)
        else:
            result = transform(*args.apply)
            result["status"] = "PASS"
    except Exception as exc:
        result, code = {"status": "FAIL", "error": str(exc)}, 1
    if args.result_json:
        with args.result_json.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2)
    if sys.stdout:
        print(json.dumps(result, ensure_ascii=False))
    return code


def default_output(source):
    source = Path(source)
    return source.with_name(source.stem + "_简体中文.iso")


def gui(probe_report=None):
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
    root = tk.Tk()
    root.title(TITLE)
    root.geometry("770x410")
    root.resizable(False, False)
    frame = ttk.Frame(root, padding=20)
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text=TITLE, font=("Microsoft YaHei UI", 14, "bold")).pack(anchor="w")
    ttk.Label(frame, text=f"选择日版原盘 {DISC_ID}，生成一个新的汉化 ISO。原版文件会保留。", padding=(0, 10, 0, 14)).pack(anchor="w")
    source, target = tk.StringVar(), tk.StringVar()
    buttons = []

    def choose_source():
        value = filedialog.askopenfilename(title="选择未修改的日版 ISO", filetypes=[("PSP ISO", "*.iso")])
        if value:
            source.set(value)
            target.set(str(default_output(value)))

    source.trace_add("write", lambda *args: target.set(str(default_output(source.get()))) if source.get() else target.set(""))

    for label, variable, command in (("原版 ISO", source, choose_source), ("输出 ISO", target, None)):
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text=label, width=10).pack(side="left")
        ttk.Entry(row, textvariable=variable, state="normal" if command else "readonly").pack(side="left", fill="x", expand=True, padx=(0, 8))
        if command:
            button = ttk.Button(row, text="浏览…", command=command)
            button.pack(side="right")
            buttons.append(button)
    status = tk.StringVar(value="")
    ttk.Label(frame, textvariable=status, padding=(0, 12, 0, 8)).pack(anchor="w")
    progressbar = ttk.Progressbar(frame, maximum=100)
    progressbar.pack(fill="x")
    events = queue.Queue()
    running = [False]

    def poll():
        try:
            while True:
                kind, value = events.get_nowait()
                if kind == "progress":
                    fraction, text = value
                    progressbar["value"] = fraction * 100
                    status.set(text)
                else:
                    running[0] = False
                    for button in buttons:
                        button["state"] = "normal"
                    if kind == "done":
                        messagebox.showinfo("已完成", "新的汉化 ISO 已生成并校验：\n" + value["output"])
                    else:
                        status.set("未完成：请按提示检查文件。")
                        messagebox.showerror("未完成", str(value))
        except queue.Empty:
            pass
        root.after(100, poll)

    def start():
        if not source.get() or not target.get():
            messagebox.showinfo("请选择文件", "请先选择原版 ISO 和新文件的保存位置。")
            return
        running[0] = True
        for button in buttons:
            button["state"] = "disabled"

        # Read Tk variables on the UI thread before starting the worker.
        selected_source, selected_target = source.get(), target.get()

        def safe_worker():
            try:
                result = transform(selected_source, selected_target, lambda n, t: events.put(("progress", (n / 100, t))))
                events.put(("done", result))
            except Exception as exc:
                events.put(("error", str(exc)))
        threading.Thread(target=safe_worker, daemon=True).start()

    button = ttk.Button(frame, text="生成汉化 ISO", command=start)
    button.pack(anchor="e", pady=15)
    buttons.append(button)
    root.protocol("WM_DELETE_WINDOW", lambda: messagebox.showinfo("正在生成", "请等待当前生成和校验完成。") if running[0] else root.destroy())
    poll()
    if probe_report:
        def probe():
            root.update_idletasks()
            all_widgets = []
            def walk(parent):
                for widget in parent.winfo_children():
                    all_widgets.append(widget)
                    walk(widget)
            walk(root)
            fits = all(w.winfo_ismapped() and w.winfo_rootx() >= root.winfo_rootx()
                       and w.winfo_rooty() >= root.winfo_rooty()
                       and w.winfo_rootx() + w.winfo_width() <= root.winfo_rootx() + root.winfo_width()
                       and w.winfo_rooty() + w.winfo_height() <= root.winfo_rooty() + root.winfo_height()
                       for w in all_widgets)
            result = {"title": root.title(), "mapped": bool(root.winfo_ismapped()),
                      "buttons": [str(b.cget("text")) for b in buttons], "all_widgets_fit": fits,
                      "client_size": [root.winfo_width(), root.winfo_height()],
                      "payload_checked": bool(read_payload()), "game_launched": False}
            with Path(probe_report).open("x", encoding="utf-8") as stream:
                json.dump(result, stream, ensure_ascii=False, indent=2)
            root.destroy()
        root.after(1200, probe)
    root.mainloop()



if __name__ == "__main__":
    sys.exit(main())
