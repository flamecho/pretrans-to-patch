"""Resource-free tests for the optional PSP file-copy/growth extension."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import struct
import subprocess
import sys
import zipfile
import zlib
import pycdlib
from iso_files import ISOImage
from build_payload import build
SECTOR = 2048
FORMAT = "PSP_ISO_FILE_COPY_ZLIB_V2"

def save(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", "utf-8")

def stage(message):
    print(message, flush=True)

def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def independent_key(path):
    return "/" + "/".join(re.sub(r";\d+$", "", part).upper() for part in path.strip("/").split("/"))

def independently_read(path):
    image = pycdlib.PyCdlib()
    image.open(str(path))
    views = {}
    try:
        for label, argument in (("primary", "iso_path"), ("joliet", "joliet_path")):
            if label == "joliet" and not image.has_joliet():
                continue
            files = {}
            for directory, _, names in image.walk(**{argument: "/"}):
                for name in names:
                    actual = directory.rstrip("/") + "/" + name
                    class DigestSink:
                        def __init__(self):
                            self.digest = hashlib.sha256()
                            self.size = 0

                        def write(self, block):
                            self.digest.update(block)
                            self.size += len(block)
                            return len(block)

                    sink = DigestSink()
                    image.get_file_from_iso_fp(sink, blocksize=8 << 20, **{argument: actual})
                    key = independent_key(actual)
                    assert key not in files
                    files[key] = {"size": sink.size, "sha256": sink.digest.hexdigest()}
            views[label] = files
    finally:
        image.close()
    return views

def assert_inventory(path, rows):
    expected = {r["path"]: {"size": r["size"], "sha256": r["sha256"]} for r in rows}
    views = independently_read(path)
    assert views and all(files == expected for files in views.values()), str(path)
    return list(views)

def make_iso(path, files):
    image = pycdlib.PyCdlib()
    image.new(interchange_level=4, joliet=3, vol_ident="COMPAT_TEST_ONLY")
    directories = sorted({str(parent) for name in files for parent in PurePosixPath(name).parents if str(parent) != "/"}, key=lambda s: (s.count("/"), s))
    for name in directories:
        image.add_directory(iso_path=name, joliet_path=name)
    handles = []
    for name, value in sorted(files.items(), reverse=True):
        handle = io.BytesIO(value)
        handles.append(handle)
        image.add_fp(handle, len(value), iso_path=name + ";1", joliet_path=name)
    try:
        image.write(str(path))
    finally:
        image.close()

def update_volume(stream, descriptors):
    stream.seek(0, 2)
    end = stream.tell()
    stream.write(bytes((-end) % SECTOR))
    blocks = (end + SECTOR - 1) // SECTOR
    for offset in descriptors:
        stream.seek(offset + 80)
        stream.write(struct.pack("<I", blocks) + struct.pack(">I", blocks))

def separate_joliet_copy(path, member):
    with ISOImage(path) as image:
        entries = image.aliases[member]
        primary_at = image.files[member]["records"][0]["record_at"]
        chosen = next(e for e in entries if e["records"][0]["record_at"] != primary_at)
        assert len(chosen["records"]) == 1
        value = image.read_entry(chosen, 0, chosen["size"])
        record_at = chosen["records"][0]["record_at"]
        descriptors = image.descriptors[:]
    with path.open("r+b") as stream:
        stream.seek(0, 2)
        stream.write(bytes((-stream.tell()) % SECTOR))
        at = stream.tell()
        stream.write(value)
        stream.seek(record_at + 2)
        stream.write(struct.pack("<I", at // SECTOR) + struct.pack(">I", at // SECTOR))
        update_volume(stream, descriptors)

def split_extent(path, member, cut):
    with ISOImage(path) as image:
        entries = image.aliases[member]
        assert all(len(e["records"]) == 1 and len(e["spans"]) == 1 for e in entries)
        assert all(e["spans"] == entries[0]["spans"] for e in entries)
        size = entries[0]["size"]
        old = entries[0]["spans"][0]["physical"]
        record_positions = sorted({e["records"][0]["record_at"] for e in entries})
        descriptors = image.descriptors[:]
    assert 0 < cut < size and cut % SECTOR == 0
    with path.open("rb") as source, path.open("r+b") as stream:
        stream.seek(0, 2)
        stream.write(bytes((-stream.tell()) % SECTOR))
        tail_at = stream.tell()
        source.seek(old + cut)
        remaining = size - cut
        while remaining:
            value = source.read(min(remaining, 8 << 20))
            assert value
            stream.write(value)
            remaining -= len(value)
        for at in record_positions:
            sector = at // SECTOR * SECTOR
            offset = at - sector
            stream.seek(sector)
            directory = bytearray(stream.read(SECTOR))
            length = directory[offset]
            assert directory[-length:] == bytes(length), "Fixture directory needs another sector"
            first = bytearray(directory[offset:offset + length])
            second = bytearray(first)
            first[25] |= 0x80
            first[10:18] = struct.pack("<I", cut) + struct.pack(">I", cut)
            second[25] &= 0x7f
            second[2:10] = struct.pack("<I", tail_at // SECTOR) + struct.pack(">I", tail_at // SECTOR)
            second[10:18] = struct.pack("<I", size - cut) + struct.pack(">I", size - cut)
            directory = directory[:offset] + first + second + directory[offset + length:-length]
            assert len(directory) == SECTOR
            stream.seek(sector)
            stream.write(directory)
        update_volume(stream, descriptors)

def call_app(project, args, result):
    command = [str(project / "dist" / (project.name + ".exe"))] if (project / "dist" / (project.name + ".exe")).exists() else [sys.executable, str(project / "patcher.py")]
    child_env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    value = subprocess.run(command + list(map(str, args)) + ["--result-json", str(result)], capture_output=True, text=True, encoding="utf-8", env=child_env, timeout=900)
    actual = json.loads(result.read_text("utf-8"))
    return value.returncode, actual

def run_synthetic():
    root = WORK
    assert not root.exists(), "Keep previous fixtures; use a fresh --workdir"
    root.mkdir(parents=True)
    project = root / "project"
    before = {"/UMD_DATA.BIN": b"RESOURCE_FREE_TEST", "/PSP_GAME/EQUAL.BIN": bytes(range(256)) * 512,
              "/PSP_GAME/GROW.BIN": bytes(range(256)) * 768}
    after = dict(before)
    after["/PSP_GAME/EQUAL.BIN"] = before["/PSP_GAME/EQUAL.BIN"][:3000] + b"A" * 3200 + before["/PSP_GAME/EQUAL.BIN"][6200:]
    after["/PSP_GAME/GROW.BIN"] = before["/PSP_GAME/GROW.BIN"] + b"GROWTH" * 1000
    source = root / "source.iso"
    make_iso(source, before)
    replacements = root / "replacements"
    for name in before:
        if before[name] != after[name]:
            path = replacements / name.lstrip("/")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(after[name])
    try:
        build(source, replacements, root / "guard_refused", "合成测试", "SYNTHETIC", "test")
    except ValueError as error:
        assert "--allow-growth" in str(error) and not (root / "guard_refused").exists()
    else:
        raise AssertionError("Growth requires deliberate extension selection")
    build(source, replacements, project, "纯合成兼容验证", "SYNTHETIC", "test", allow_growth=True)
    expected = [{"path": name, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()} for name, data in after.items()]
    successes, failures = [], [{"case": "builder_growth_guard", "error": "Explicit --allow-growth required"}]
    alternate = root / "multiextent_alias.iso"
    shutil.copyfile(source, alternate)
    separate_joliet_copy(alternate, "/PSP_GAME/EQUAL.BIN")
    split_extent(alternate, "/PSP_GAME/GROW.BIN", 4096)
    equal_multi = root / "equal_multiextent.iso"
    shutil.copyfile(source, equal_multi)
    split_extent(equal_multi, "/PSP_GAME/EQUAL.BIN", 4096)
    for label, value in (("primary_joliet", source), ("growth_multiextent_and_distinct_equal_alias", alternate), ("equal_multiextent", equal_multi)):
        output = root / f"{label}_patched.iso"
        code, result = call_app(project, ["--apply", value, output], root / f"{label}.json")
        assert code == 0 and result["status"] == "PASS", result
        assert_inventory(output, expected)
        assert result["original_tail_preserved"]
        successes.append({"case": label, "result": result})

    def reject(label, arguments):
        code, result = call_app(project, arguments, root / f"refusal_{label}.json")
        assert code != 0 and result["status"] == "FAIL", label
        failures.append({"case": label, "error": result["error"]})

    reject("same_path", ["--apply", source, source])
    reject("existing_output", ["--apply", source, root / "primary_joliet_patched.iso"])
    existing_partial = root / "existing.iso.partial"
    existing_partial.write_bytes(b"PRESERVE_PARTIAL")
    reject("existing_partial", ["--apply", source, root / "existing.iso"])
    assert existing_partial.read_bytes() == b"PRESERVE_PARTIAL"
    wrong = root / "same_size_wrong.iso"
    shutil.copyfile(source, wrong)
    with ISOImage(wrong) as image:
        at = image.files["/UMD_DATA.BIN"]["spans"][0]["physical"]
    with wrong.open("r+b") as stream:
        stream.seek(at)
        stream.write(b"X")
    reject("same_size_corruption", ["--apply", wrong, root / "wrong_refused.iso"])
    for label, content in (("missing", {k: v for k, v in before.items() if "GROW" not in k}), ("extra", {**before, "/EXTRA.BIN": b"X"})):
        path = root / f"{label}.iso"
        make_iso(path, content)
        reject(label, ["--apply", path, root / f"{label}_refused.iso"])
    mismatch = root / "alias_wrong.iso"
    shutil.copyfile(source, mismatch)
    separate_joliet_copy(mismatch, "/PSP_GAME/EQUAL.BIN")
    with ISOImage(mismatch) as image:
        primary_at = image.files["/PSP_GAME/EQUAL.BIN"]["spans"][0]["physical"]
        at = next(e["spans"][0]["physical"] for e in image.aliases["/PSP_GAME/EQUAL.BIN"] if e["spans"][0]["physical"] != primary_at)
    with mismatch.open("r+b") as stream:
        stream.seek(at)
        stream.write(b"X")
    reject("joliet_copy_corruption", ["--apply", mismatch, root / "alias_refused.iso"])
    for label in ("bad_endian", "overlap", "truncated"):
        path = root / f"{label}.iso"
        shutil.copyfile(source, path)
        with ISOImage(path) as image:
            entry = image.files["/PSP_GAME/GROW.BIN"]
            at = entry["records"][0]["record_at"]
            other = image.files["/PSP_GAME/EQUAL.BIN"]["records"][0]["lba"]
            truncate_at = entry["spans"][0]["physical"] + 1
        with path.open("r+b") as stream:
            if label == "bad_endian":
                stream.seek(at + 6)
                stream.write(b"\xff\xff\xff\xff")
            elif label == "overlap":
                stream.seek(at + 2)
                stream.write(struct.pack("<I", other) + struct.pack(">I", other))
            else:
                stream.truncate(truncate_at)
        reject(label, ["--apply", path, root / f"{label}_refused.iso"])
    saved_payload = (project / "payload.zip").read_bytes()
    with (project / "payload.zip").open("ab") as stream:
        stream.write(b"IDENTITY_DRIFT")
    reject("embedded_payload_corruption", ["--self-check"])
    (project / "payload.zip").write_bytes(saved_payload)
    assert all(not p.exists() for p in root.glob("*_refused.iso"))
    exe_evidence = None
    if BUILD_EXE:
        with (root / "exe-build.log").open("w", encoding="utf-8") as log:
            subprocess.run([sys.executable, str(project / "build_windows.py"), "--name", "project"], check=True, stdout=log, stderr=subprocess.STDOUT, timeout=300)
        exe = project / "dist/project.exe"
        subprocess.run([str(exe), "--self-check", "--result-json", str(root / "exe-self-check.json")], check=True, timeout=60)
        subprocess.run([str(exe), "--gui-self-test", str(root / "exe-gui.json")], check=True, timeout=60)
        gui = json.loads((root / "exe-gui.json").read_text("utf-8"))
        assert gui["mapped"] and gui["all_widgets_fit"] and gui["buttons"] == ["浏览…", "生成汉化 ISO"]
        output = root / "exe_multiextent_patched.iso"
        code, applied = call_app(project, ["--apply", alternate, output], root / "exe-apply.json")
        assert code == 0 and applied["status"] == "PASS"
        assert_inventory(output, expected)
        exe_evidence = {"sha256": sha(exe), "size": exe.stat().st_size, "actual_gui_and_generation_passed": True}
    result = {"status": "PASS", "resource_free": True, "successes": successes, "refusals": failures, "windows_exe": exe_evidence, "runtime_tested": False}
    save(REPORT / "extension-test-report.json", result)
    stage(f"文件内差分/增长扩展合成验证通过：{len(successes)}类多视图/分段布局、{len(failures)}类拒绝条件；未启动游戏。")
    print(json.dumps({"status": "PASS", "successes": len(successes), "refusals": len(failures)}, ensure_ascii=False))

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workdir", type=Path, required=True)
    parser.add_argument("--build-exe", action="store_true")
    args = parser.parse_args()
    WORK = REPORT = args.workdir.resolve()
    BUILD_EXE = args.build_exe
    run_synthetic()
